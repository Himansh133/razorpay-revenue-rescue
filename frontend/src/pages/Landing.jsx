import { useState } from 'react'
import { ArrowRight, ArrowUpRight, CircleAlert, FileText, Mail, RotateCcw, ScanSearch, ShieldCheck, SlidersHorizontal } from 'lucide-react'
import './landing.css'

const money = value => '₹' + value.toLocaleString('en-IN')
const steps = [
  [ScanSearch, 'Find overdue invoices', 'Rank unpaid invoices using payment history, invoice age and the amount due.'],
  [SlidersHorizontal, 'Compare 70 offers', 'Compare ten discounts across seven payment terms. See which offer meets your minimum and has the highest expected return.'],
  [Mail, 'Follow up and track', 'Review the offer, send a Razorpay link by email or SMS and track payment in the dashboard.'],
]

function OfferDemo() {
  const [discount, setDiscount] = useState(10)
  const [preview, setPreview] = useState(false)
  const amount = 50000
  const floor = 40000
  const offer = amount * (100 - discount) / 100
  const valid = offer >= floor
  const limit = Math.round((amount - floor) / amount * 100)
  return (
    <section id="demo" className="sample" aria-label="Interactive invoice demo">
      <div className="preview-bar line">
        <span>Settlement preview</span>
        <span>Sample data</span>
      </div>
      <div className="paper">
        <div className="receipt">
          <div className="line">
            <span className="invoice"><FileText size={16}/> INV-1042</span>
            <span className="overdue">32 days overdue</span>
          </div>
          <div className="line total">
            <div>
              <span>Invoice amount {money(amount)}</span>
              <h2>{money(offer)}</h2>
              <strong>Proposed payment</strong>
            </div>
            <div className="offer-ring" style={{'--share': (100 - discount) + '%'}}>
              <div><b>{100 - discount}%</b>retained</div>
            </div>
          </div>
        </div>
        <div className="controls">
          {preview ? (
            <>
              <div className="message">
                <strong>Customer message</strong>
                <p>Hi, we can settle invoice INV-1042 for {money(offer)} if paid within 7 days. That saves you {money(amount - offer)}.</p>
                <small>This preview stays in your browser.</small>
              </div>
              <button className="action" onClick={() => setPreview(false)}><RotateCcw size={16}/> Adjust offer</button>
            </>
          ) : (
            <>
              <div className="line"><label htmlFor="discount">Discount</label><b>{discount}%</b></div>
              <input id="discount" type="range" min="5" max="50" step="5" value={discount}
                aria-valuetext={discount + '% discount'} onChange={e => setDiscount(Number(e.target.value))}/>
              <div className="line limits">
                <span>5%</span>
                <span className="threshold" style={{left: ((limit - 5) / 45 * 100) + '%'}}>{limit}% limit</span>
                <span>50%</span>
              </div>
              <div aria-live="polite" className={valid ? 'floor' : 'floor blocked'}>
                {valid ? <ShieldCheck size={16}/> : <CircleAlert size={16}/>}
                {offer === floor ? 'At' : money(Math.abs(offer - floor))} {offer === floor ? '' : valid ? 'above' : 'below'} your {money(floor)} minimum
              </div>
              <button className="action" disabled={!valid} onClick={() => setPreview(true)}>
                {valid ? <>Preview message <ArrowRight size={16}/></> : `Reduce discount to ${limit}% or less`}
              </button>
            </>
          )}
        </div>
      </div>
    </section>
  )
}

export default function Landing() {
  return (
    <div className="landing">
      <header className="wrap line">
        <a className="brand" href="/"><img src="/favicon.svg" alt="" width="36"/>Revenue Rescue</a>
        <nav><a href="#demo">Demo</a><a href="#workflow">How it works</a><a href="#faq">FAQ</a></nav>
        <a className="login" href="/dashboard">Dashboard <ArrowUpRight size={16}/></a>
      </header>
      <main>
        <section className="hero wrap">
          <div>
            <h1>Turn overdue invoices into <em>paid invoices.</em></h1>
            <p>Prioritize overdue invoices, compare settlement offers and follow up with a Razorpay payment link.</p>
            <div className="actions">
              <a className="action" href="#demo" onClick={() => document.getElementById('discount')?.focus()}>Try the demo <ArrowRight size={16}/></a>
              <a href="#workflow">How it works</a>
            </div>
          </div>
          <OfferDemo/>
        </section>
        <section className="workflow" id="workflow">
          <div className="wrap">
            <h2>How it works</h2>
            <div className="steps">{steps.map(([Icon, title, description], i) =>
              <article key={title}>
                <div className="line"><Icon size={16}/><span>Step {i+1}</span></div>
                <h3>{title}</h3><p>{description}</p>
              </article>
            )}</div>
          </div>
        </section>
        <section id="faq" className="wrap">
          <h2>Common questions</h2>
          <div>
            <details><summary>What does the AI do?</summary><p>DeepSeek interprets your questions and calls invoice tools. A separate model estimates acceptance. The backend checks each offer against your minimum and calculates expected return.</p></details>
            <details><summary>Does the demo contact customers?</summary><p>No. The slider uses a fictional ₹50,000 invoice and a ₹40,000 minimum. The message stays in your browser.</p></details>
            <details><summary>Who can open the dashboard?</summary><p>The dashboard and its API require administrator credentials. Only signed-in operators can use the recovery tools.</p></details>
          </div>
        </section>
      </main>
      <footer className="wrap line"><a className="brand" href="/"><img src="/favicon.svg" alt="" width="30"/>Revenue Rescue</a>
        <a href="#demo">Try the demo <ArrowUpRight size={16}/></a>
      </footer>
    </div>
  )
}
