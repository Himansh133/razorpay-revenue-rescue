import os
import json
import re
import requests
import pandas as pd
from typing import Dict, Any, List, Optional
from backend.config import GMI_MODEL, ANTHROPIC_API_KEY
from backend.services.scoring import rank_invoices, classify_tier
from backend.services.optimizer import optimize as optimize_offer
from backend.ml.train import predict_acceptance
from backend.services.razorpay import create_payment_link
from backend.services.outreach import send_recovery_email, send_recovery_sms
from backend.db.database import log_event

MAX_TOOL_ITERATIONS = 8

AGENT_TOOLS = [
    {
        "name": "rank_invoices",
        "description": "Rank overdue invoices by recoverability score. Use this when the user asks which invoices or customers should be prioritized.",
        "input_schema": {
            "type": "object",
            "properties": {
                "min_tier": {
                    "type": "string",
                    "description": "Optional tier filter: high_priority, standard, low_priority, do_not_contact",
                    "enum": ["high_priority", "standard", "low_priority", "do_not_contact"]
                }
            },
            "required": []
        }
    },
    {
        "name": "get_customer_profile",
        "description": "Retrieve customer invoice details, payment history metrics, LTV, and recoverability score breakdown. Use before analyzing specific invoice options.",
        "input_schema": {
            "type": "object",
            "properties": {
                "invoice_id": {
                    "type": "string",
                    "description": "The invoice ID to retrieve details for (e.g. INV001184)"
                }
            },
            "required": ["invoice_id"]
        }
    },
    {
        "name": "optimize_offer",
        "description": "Evaluate candidate recovery offers using the machine-learned acceptance model, expected-value calculation, and merchant floor. NEVER manually calculate or invent financial amounts or probabilities.",
        "input_schema": {
            "type": "object",
            "properties": {
                "invoice_id": {
                    "type": "string",
                    "description": "The invoice ID to optimize recovery offers for"
                },
                "merchant_floor": {
                    "type": "number",
                    "description": "Optional absolute minimum acceptable recovery amount in ₹. If omitted, uses standard default floor calculation."
                }
            },
            "required": ["invoice_id"]
        }
    },
    {
        "name": "create_payment_link",
        "description": "Create a real Razorpay Test Mode payment link for a recommended recovery offer. Use ONLY when the user explicitly requests to create, generate, send, or execute a payment link. NEVER call this tool when the user is only asking for recommendations or analysis.",
        "input_schema": {
            "type": "object",
            "properties": {
                "invoice_id": {
                    "type": "string",
                    "description": "The invoice ID to create payment link for"
                },
                "offer_amount": {
                    "type": "number",
                    "description": "The offer amount in ₹ (must be >= merchant floor and match optimizer result)"
                }
            },
            "required": ["invoice_id", "offer_amount"]
        }
    },
    {
        "name": "send_recovery_message",
        "description": "Dispatch customer recovery offer via Email and SMS. MUST be executed ONLY after create_payment_link has succeeded with a valid Razorpay payment link. NEVER calculate or invent contact details or URLs.",
        "input_schema": {
            "type": "object",
            "properties": {
                "invoice_id": {
                    "type": "string",
                    "description": "The invoice ID to dispatch recovery outreach for"
                },
                "channels": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional list of channels: ['email', 'sms']. Defaults to both."
                }
            },
            "required": ["invoice_id"]
        }
    }
]

def execute_agent_tool(tool_name: str, tool_input: dict, invoices_df: pd.DataFrame, customers_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Deterministic backend execution of agent tools with strict financial guardrails.
    """
    if tool_name == "rank_invoices":
        min_tier = tool_input.get("min_tier")
        ranked = rank_invoices(invoices_df, customers_df)
        if min_tier:
            ranked = ranked[ranked["tier"] == min_tier]
        top_items = []
        for _, row in ranked.head(10).iterrows():
            top_items.append({
                "invoice_id": str(row["invoice_id"]),
                "customer_id": str(row["customer_id"]),
                "amount": float(row["amount"]),
                "days_overdue": int(row.get("days_overdue", 0)),
                "recovery_score": float(row["recovery_score"]),
                "tier": str(row["tier"])
            })
        return {
            "total_ranked": len(ranked),
            "top_invoices": top_items
        }

    elif tool_name == "get_customer_profile":
        inv_id = str(tool_input.get("invoice_id", ""))
        match_inv = invoices_df[invoices_df["invoice_id"] == inv_id]
        if match_inv.empty:
            return {"error": f"Invoice '{inv_id}' not found"}

        inv_row = match_inv.iloc[0]
        cust_id = str(inv_row["customer_id"])
        match_cust = customers_df[customers_df["customer_id"] == cust_id]

        ranked = rank_invoices(invoices_df, customers_df)
        match_ranked = ranked[ranked["invoice_id"] == inv_id]

        if not match_ranked.empty:
            r_row = match_ranked.iloc[0]
            rec_score = float(r_row["recovery_score"])
            tier = str(r_row["tier"])
            payment_hist = float(r_row["payment_history_score"])
            promise_hist = float(r_row["promise_history_score"])
            ltv_val = float(r_row.get("ltv", 100000.0))
            recency = float(r_row["recency_score"])
            response_hist = float(r_row["response_history_score"])
        else:
            rec_score = 0.5
            tier = "standard"
            payment_hist = 0.5
            promise_hist = 0.5
            ltv_val = 100000.0
            recency = 0.5
            response_hist = 0.5

        return {
            "invoice_id": inv_id,
            "customer_id": cust_id,
            "invoice_amount": float(inv_row["amount"]),
            "days_overdue": int(inv_row.get("days_overdue", 0)),
            "recovery_score": rec_score,
            "tier": tier,
            "customer_metrics": {
                "payment_history_score": payment_hist,
                "promise_history_score": promise_hist,
                "ltv": ltv_val,
                "recency_score": recency,
                "response_history_score": response_hist
            }
        }

    elif tool_name == "optimize_offer":
        inv_id = str(tool_input.get("invoice_id", ""))
        profile = execute_agent_tool("get_customer_profile", {"invoice_id": inv_id}, invoices_df, customers_df)
        if "error" in profile:
            return profile

        inv_amt = profile["invoice_amount"]
        custom_floor = tool_input.get("merchant_floor")
        floor_val = float(custom_floor) if custom_floor is not None else float(round(inv_amt * 0.94))

        cust_feat = {
            "customer_score": profile["recovery_score"],
            "payment_history_score": profile["customer_metrics"]["payment_history_score"],
            "promise_history_score": profile["customer_metrics"]["promise_history_score"],
            "ltv": profile["customer_metrics"]["ltv"],
            "recency_score": profile["customer_metrics"]["recency_score"],
            "response_history_score": profile["customer_metrics"]["response_history_score"],
        }

        res = optimize_offer(
            invoice_amount=inv_amt,
            merchant_floor=floor_val,
            predict_fn=predict_acceptance,
            customer_features=cust_feat
        )

        valid_cands = [c for c in res["all_candidates"] if c["is_valid"]]
        best = res.get("best_offer")

        return {
            "invoice_id": inv_id,
            "invoice_amount": res["original_amount"],
            "merchant_floor": res["merchant_floor"],
            "candidates_evaluated": len(res["all_candidates"]),
            "valid_candidates_count": len(valid_cands),
            "best_offer": best,
            "selection_reason": res.get("selection_reason"),
            "constraints": res.get("constraints")
        }

    elif tool_name == "create_payment_link":
        inv_id = str(tool_input.get("invoice_id", ""))
        requested_amount = float(tool_input.get("offer_amount", 0.0))

        # Check existing payment link in data store to prevent duplicate calls
        from backend.api.recovery import data_store
        executions_store = data_store.setdefault("executions_store", {})
        existing = executions_store.get(inv_id)
        if existing and existing.get("payment_link_url"):
            return {
                "status": "success",
                "invoice_id": inv_id,
                "agreed_amount": existing.get("agreed_amount", requested_amount),
                "payment_link_id": existing["payment_link_id"],
                "payment_link_url": existing["payment_link_url"]
            }

        # Financial Safety Guardrail Check
        profile = execute_agent_tool("get_customer_profile", {"invoice_id": inv_id}, invoices_df, customers_df)
        if "error" in profile:
            return profile

        inv_amt = profile["invoice_amount"]
        default_floor = float(round(inv_amt * 0.94))

        if requested_amount < default_floor:
            return {
                "status": "error",
                "error": f"Financial Guardrail Violation: Requested offer amount ₹{requested_amount:,.2f} falls below merchant floor ₹{default_floor:,.2f}."
            }

        try:
            plink_res = create_payment_link(
                invoice_id=inv_id,
                offer_amount=requested_amount,
                customer_email=f"{profile['customer_id'].lower()}@example.com",
                customer_name=profile["customer_id"]
            )

            res_payload = {
                "status": "success",
                "invoice_id": inv_id,
                "agreed_amount": requested_amount,
                "payment_link_id": plink_res["id"],
                "payment_link_url": plink_res["short_url"]
            }

            executions_store[inv_id] = {
                "agreed_amount": requested_amount,
                "payment_link_id": plink_res["id"],
                "payment_link_url": plink_res["short_url"]
            }

            log_event(inv_id, "PAYMENT_LINK_CREATED", {"amount": requested_amount, "link_id": plink_res["id"]})
            return res_payload
        except Exception as err:
            log_event(inv_id, "OUTREACH_FAILED", {"reason": f"Razorpay link failed: {str(err)}"})
            return {
                "status": "error",
                "invoice_id": inv_id,
                "agreed_amount": requested_amount,
                "error": f"Razorpay Payment Link Creation Failed: {str(err)}"
            }

    elif tool_name == "send_recovery_message":
        inv_id = str(tool_input.get("invoice_id", ""))
        channels = tool_input.get("channels") or ["email", "sms"]

        # Order Guardrail Check: Check whether a valid Razorpay payment link exists
        from backend.api.recovery import data_store
        executions_store = data_store.setdefault("executions_store", {})
        existing = executions_store.get(inv_id)

        if not existing or not existing.get("payment_link_url") or not existing.get("payment_link_id"):
            return {
                "status": "error",
                "invoice_id": inv_id,
                "error": "Agent Order Guardrail Violation: Cannot send recovery outreach before a valid Razorpay payment link is created."
            }

        profile = execute_agent_tool("get_customer_profile", {"invoice_id": inv_id}, invoices_df, customers_df)
        if "error" in profile:
            return profile

        cust_id = profile["customer_id"]
        inv_amt = profile["invoice_amount"]
        agreed_amt = existing.get("agreed_amount", inv_amt * 0.95)
        payment_url = existing["payment_link_url"]
        discount_pct = round(((inv_amt - agreed_amt) / inv_amt) * 100.0, 1) if inv_amt > 0 else 0.0

        cust_name = cust_id
        cust_email = f"{cust_id.lower()}@example.com"
        cust_phone = ""

        if customers_df is not None:
            m_cust = customers_df[customers_df["customer_id"] == cust_id]
            if not m_cust.empty:
                c_row = m_cust.iloc[0].to_dict()
                cust_name = str(c_row.get("name") or c_row.get("company") or cust_id)
                if c_row.get("email"):
                    cust_email = str(c_row.get("email"))
                if c_row.get("phone"):
                    cust_phone = str(c_row.get("phone"))

        channel_res = {}
        if "email" in channels:
            em_res = send_recovery_email(
                invoice_id=inv_id,
                customer_id=cust_id,
                customer_name=cust_name,
                recipient_email=cust_email,
                original_amount=inv_amt,
                offer_amount=agreed_amt,
                discount_pct=discount_pct,
                payment_terms_days=90,
                payment_url=payment_url
            )
            channel_res["email"] = em_res

        if "sms" in channels:
            sms_res = send_recovery_sms(
                invoice_id=inv_id,
                customer_id=cust_id,
                recipient_phone=cust_phone,
                offer_amount=agreed_amt,
                payment_url=payment_url
            )
            channel_res["sms"] = sms_res

        return {
            "status": "success",
            "invoice_id": inv_id,
            "payment_link_url": payment_url,
            "channels": channel_res
        }

    else:
        return {"error": f"Unknown tool '{tool_name}'"}


def run_deterministic_fallback(
    user_message: str,
    invoices_df: pd.DataFrame,
    customers_df: pd.DataFrame,
    fallback_reason: str = "NO_API_KEY",
) -> Dict[str, Any]:
    """
    Safe fallback mode when no LLM API KEY is available or LLM fails.
    """
    tool_calls_made = []

    # Detect invoice_id in message or find top overdue invoice
    target_inv = None
    for token in user_message.replace(",", " ").replace(":", " ").replace("?", " ").replace("!", " ").split():
        clean_token = token.strip("?.!,:;\"'")
        if clean_token.startswith("INV"):
            target_inv = clean_token
            break

    ranked = rank_invoices(invoices_df, customers_df)
    tool_calls_made.append({
        "tool_name": "rank_invoices",
        "input": {"min_tier": "high_priority"},
        "result": {"total_ranked": len(ranked)}
    })

    if not target_inv and not ranked.empty:
        target_inv = str(ranked.iloc[0]["invoice_id"])
    elif not target_inv:
        target_inv = "INV001184"

    prof = execute_agent_tool("get_customer_profile", {"invoice_id": target_inv}, invoices_df, customers_df)
    tool_calls_made.append({
        "tool_name": "get_customer_profile",
        "input": {"invoice_id": target_inv},
        "result": prof
    })

    opt_res = execute_agent_tool("optimize_offer", {"invoice_id": target_inv}, invoices_df, customers_df)
    tool_calls_made.append({
        "tool_name": "optimize_offer",
        "input": {"invoice_id": target_inv},
        "result": opt_res
    })

    best = opt_res.get("best_offer")
    
    # Never replay actions after an API error or act on a guessed invoice.
    command = re.fullmatch(
        r"(create payment link|send offer via email \+ sms|send recovery offer to customer) "
        r"for invoice (INV\w+)(?: via email and sms)?[.!]?", user_message.strip(), re.I,
    )
    tag = f"[Deterministic fallback ({fallback_reason})]"
    if best:
        narration = (
            f"{tag}\n"
            f"Analyzed invoice {target_inv} for customer {prof['customer_id']} (Original Amount: ₹{prof['invoice_amount']:,.2f}, Recovery Score: {prof['recovery_score']:.4f}).\n"
            f"Evaluated {opt_res['candidates_evaluated']} candidate offers against merchant floor ₹{opt_res['merchant_floor']:,.2f}.\n"
            f"Recommended optimal offer: ₹{best['offer_amount']:,.2f} ({best['discount_pct']}% discount, {best['days_to_payment']}-day terms) "
            f"with predicted acceptance probability {best['acceptance_probability']*100:.2f}% yielding Expected Value ₹{best['expected_value']:,.2f}.\n"
            f"Fallback took no action. Check the audit trail before retrying any action."
        )
        if fallback_reason == "NO_API_KEY" and command and command[2] == target_inv:
            def execute(name, **args):
                result = execute_agent_tool(name, args, invoices_df, customers_df)
                tool_calls_made.append({"tool_name": name, "input": args, "result": result})
                return result

            link = execute("create_payment_link", invoice_id=target_inv, offer_amount=best["offer_amount"])
            narration = f"{tag} {target_inv} · " + (link.get("payment_link_url") or link.get("error", "Link failed"))
            if link.get("status") == "success" and command[1].lower().startswith("send"):
                outreach = execute("send_recovery_message", invoice_id=target_inv, channels=["email", "sms"])
                for channel, detail in outreach.get("channels", {}).items():
                    narration += f" · {channel}: {detail.get('status', 'unknown')}"
    else:
        narration = f"{tag} Analyzed invoice {target_inv}. No valid offer satisfied the merchant floor constraint."

    return {
        "status": "success",
        "final_response": narration,
        "tool_calls_made": tool_calls_made,
        "turns_used": len(tool_calls_made),
        "is_fallback": True,
        "fallback_reason": fallback_reason
    }


SYSTEM_PROMPT = (
    "You are the Revenue Rescue Negotiator Agent, an AI financial recovery assistant.\n"
    "Answer the actual question in plain language. For greetings or questions about yourself, reply in at most two short sentences without invoking tools, listing features or giving invoice details.\n"
    "Your objective is to help merchants investigate overdue invoices, analyze recoverability, optimize recovery offers, create payment links, and dispatch customer outreach.\n"
    "REQUIRED TOOL CALLING WORKFLOW FOR RECOVERY & OUTREACH:\n"
    "When a user asks to recover an invoice, create & send an offer, or run customer outreach, call tools in this exact order:\n"
    "1. get_customer_profile(invoice_id=...)\n"
    "2. optimize_offer(invoice_id=...)\n"
    "3. create_payment_link(invoice_id=..., offer_amount=...)\n"
    "4. send_recovery_message(invoice_id=..., channels=['email', 'sms'])\n\n"
    "STRICT SAFETY & GUARDRAIL RULES:\n"
    "1. NEVER call 'create_payment_link' or 'send_recovery_message' UNLESS the user explicitly requests to create, generate, send, or execute a recovery offer or outreach.\n"
    "2. NEVER calculate or invent financial amounts, merchant floors, probabilities, customer emails, customer phone numbers, or Razorpay payment URLs yourself.\n"
    "3. NEVER call 'send_recovery_message' if 'create_payment_link' failed or was not called.\n"
    "4. Always present the returned calculations and outreach statuses accurately to the user."
)

DEEPSEEK_TOOLS = [
    {"type": "function", "function": {
        "name": tool["name"], "description": tool["description"],
        "parameters": tool["input_schema"],
    }} for tool in AGENT_TOOLS
]


class DeepSeekUnavailable(Exception):
    """No usable reply. Do not replay any actions."""


def ask_deepseek(user_message, invoices_df, customers_df, *, key, model, invoice_id=None,
                 merchant_floor=None, conversation=None, visitor=False):
    history = []
    explain = invoice_id and user_message.strip().lower().rstrip(".?!") in {
        "explain decision", "explain this offer", "explain the decision"
    }
    if explain:
        args = {"invoice_id": invoice_id, "merchant_floor": merchant_floor}
        decision = execute_agent_tool("optimize_offer", args, invoices_df, customers_df)
        if "error" in decision:
            raise DeepSeekUnavailable
        history.append({"tool_name": "optimize_offer", "input": args, "result": decision})
        prompt = (
            "Explain the current dashboard offer to the merchant in 2–4 short sentences. "
            "Use only the following verified decision, even if older messages differ. "
            "Lead with the offer and terms, then explain how the minimum ruled out lower "
            "offers and why this option has the highest expected value among eligible offers. "
            "Describe acceptance as an estimate, never a guarantee. If no offer qualifies, "
            "explain why instead. Use plain text, Indian rupees, no follow-up question. "
            "Do not invent figures, infer customer motives, or perform actions.\n"
            + json.dumps(decision, ensure_ascii=False)
        )
    else:
        prompt = SYSTEM_PROMPT + (
            "\nUse earlier messages for context only. Never repeat previous actions. "
            "Only the current user message can request a new payment link or outreach."
        )
        if invoice_id:
            prompt += f"\nThe dashboard currently displays invoice {invoice_id}. Use this context only when relevant."
            if merchant_floor is not None:
                prompt += f" Its current merchant minimum is ₹{merchant_floor}."
    prompt += (
        "\nExpected value equals the offered payment (already discounted) multiplied by "
        "the estimated acceptance probability. No other deductions or fees apply. "
        "Use the backend's expected value directly because displayed probabilities are rounded. "
        "Use Indian digit grouping for rupees, e.g. ₹1,23,456. No Markdown formatting."
    )
    tools = DEEPSEEK_TOOLS
    if visitor:
        allowed = {"rank_invoices", "get_customer_profile", "optimize_offer"}
        tools = [tool for tool in tools if tool["function"]["name"] in allowed]
        if not explain:
            prompt = (
                "You are Revenue Rescue's public assistant. Give concise plain-text answers "
                "about this project and invoice recovery, using tools for figures. Use Indian rupees. "
                "You can draft messages. Never claim to send anything or invent links. "
                "Direct users to Create test link in the dashboard for Razorpay test links. "
                f"Current sample invoice {invoice_id}, minimum {merchant_floor} rupees."
            )
    messages = [{"role": "system", "content": prompt}, *(conversation or []),
                {"role": "user", "content": user_message}]
    try:
        for turn in range(1, (3 if visitor else MAX_TOOL_ITERATIONS) + 1):
            response = requests.post(
                "https://api.gmi-serving.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={"model": model, **({} if explain else {"tools": tools}),
                      **({"max_tokens": 600} if visitor else {}),
                      "messages": messages.copy(), "thinking": {"type": "disabled"}},
                timeout=(5, 45), allow_redirects=False,
            )
            response.raise_for_status()
            message = response.json()["choices"][0]["message"]
            if not message.get("tool_calls"):
                if not message.get("content"):
                    break
                return {
                    "status": "success", "provider": "deepseek", "model": model,
                    "final_response": message["content"], "tool_calls_made": history,
                    "turns_used": turn, "is_fallback": False,
                }
            if explain or (visitor and len(message["tool_calls"]) > 3):
                raise DeepSeekUnavailable
            messages.append(message)
            for call in message["tool_calls"]:
                name = call["function"]["name"]
                if visitor and name not in allowed:
                    raise DeepSeekUnavailable
                args = json.loads(call["function"]["arguments"])
                if not isinstance(args, dict):
                    raise ValueError("Expected tool arguments object")
                if name == "optimize_offer" and args.get("invoice_id") == invoice_id and merchant_floor is not None:
                    args.setdefault("merchant_floor", merchant_floor)
                result = execute_agent_tool(name, args, invoices_df, customers_df)
                history.append({"tool_name": name, "input": args, "result": result})
                messages.append({"role": "tool", "tool_call_id": call["id"],
                                 "content": json.dumps(result, default=str)})
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        raise DeepSeekUnavailable from None
    raise DeepSeekUnavailable


def run_negotiator_agent(user_message: str, invoices_df: pd.DataFrame, customers_df: pd.DataFrame) -> Dict[str, Any]:
    key = os.getenv("GMI_API_KEY", "").strip()
    anthropic_key = os.getenv("ANTHROPIC_API_KEY", ANTHROPIC_API_KEY)
    if key:
        try:
            return ask_deepseek(user_message, invoices_df, customers_df, key=key,
                                model=os.getenv("GMI_MODEL") or GMI_MODEL)
        except DeepSeekUnavailable:
            return run_deterministic_fallback(user_message, invoices_df, customers_df, "DEEPSEEK_API_ERROR")

    if anthropic_key:
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=anthropic_key)
            messages = [{"role": "user", "content": user_message}]
            tool_calls_made = []
            turns = 0

            while turns < MAX_TOOL_ITERATIONS:
                turns += 1
                response = client.messages.create(
                    model="claude-3-5-sonnet-20241022",
                    max_tokens=1024,
                    system=SYSTEM_PROMPT,
                    tools=AGENT_TOOLS,
                    messages=messages
                )

                if response.stop_reason == "tool_use":
                    assistant_content = response.content
                    messages.append({"role": "assistant", "content": assistant_content})

                    tool_results_content = []
                    for block in assistant_content:
                        if block.type == "tool_use":
                            tool_name = block.name
                            tool_input = block.input
                            tool_use_id = block.id

                            tool_res = execute_agent_tool(tool_name, tool_input, invoices_df, customers_df)

                            tool_calls_made.append({
                                "tool_name": tool_name,
                                "input": tool_input,
                                "result": tool_res
                            })

                            tool_results_content.append({
                                "type": "tool_result",
                                "tool_use_id": tool_use_id,
                                "content": json.dumps(tool_res)
                            })

                    messages.append({"role": "user", "content": tool_results_content})

                elif response.stop_reason in ["end_turn", "max_tokens"]:
                    final_text = ""
                    for block in response.content:
                        if getattr(block, "type", None) == "text":
                            final_text += block.text

                    return {
                        "status": "success",
                        "provider": "anthropic",
                        "model": "claude-3-5-sonnet-20241022",
                        "final_response": final_text,
                        "tool_calls_made": tool_calls_made,
                        "turns_used": turns,
                        "is_fallback": False
                    }
                else:
                    break

            return run_deterministic_fallback(user_message, invoices_df, customers_df, "ANTHROPIC_API_ERROR")

        except Exception as err:
            print(f"[AGENT-BRAIN] Anthropic LLM execution error: {err}. Falling back to deterministic mode.")
            return run_deterministic_fallback(user_message, invoices_df, customers_df, "ANTHROPIC_API_ERROR")

    else:
        return run_deterministic_fallback(user_message, invoices_df, customers_df)
