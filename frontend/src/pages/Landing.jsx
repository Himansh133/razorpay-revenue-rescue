import { useState } from 'react'
import { ArrowRight, ArrowUpRight, CircleAlert, Barcode, Mail, RotateCcw, ScanSearch, ShieldCheck, SlidersHorizontal } from 'lucide-react'
import walkthrough from '../assets/revenue-rescue.mp4'
import poster from '../assets/revenue-rescue.webp'
import './landing.css'

const money = value => '₹' + value.toLocaleString('en-IN')
const steps = [
  [ScanSearch, 'Find overdue invoices', 'Rank unpaid invoices using payment history, invoice age and the amount due.'],
  [SlidersHorizontal, 'Compare 70 offers', 'See which discount and payment term give you the best expected return above your minimum.'],
  [Mail, 'Follow up and track', 'Review the offer, send a Razorpay link by email or SMS and track payment in the dashboard.'],
]

function RollingAmount({ value }) {
  return (
    <h2 className="amount" aria-live="polite" aria-atomic="true">
      <span className="sr-only">{money(value)}</span>
      <span aria-hidden="true" className="digits">
        {Array.from(money(value), (char, i) => /[0-9]/.test(char) ? (
          <span className="reel" key={i}>
            <span style={{transform: 'translateY(-' + Number(char) * 10 + '%)'}}>
              {'0123456789'.split('').map(n => <span key={n}>{n}</span>)}
            </span>
          </span>
        ) : char)}
      </span>
    </h2>
  )
}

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
      <div className="paper">
        <div className="receipt">
          <div className="line">
            <span className="invoice">Sample invoice · INV-1042</span>
            <Barcode size={36} strokeWidth={1.4} aria-hidden="true"/>
          </div>
          <p>Proposed payment</p>
          <RollingAmount value={offer}/>
          <div className="line breakdown">
            <span>Original invoice <strong>{money(amount)}</strong></span>
            <span>{100 - discount}% retained</span>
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
              <div className="line"><label htmlFor="discount">Settlement discount</label><b>{discount}%</b></div>
              <input id="discount" type="range" min="5" max="50" step="5" value={discount}
                style={{'--fill': ((discount - 5) / 45 * 100) + '%'}}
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
        <a className="brand" href="/"><img src="/favicon.svg?v=3" alt="" width="36"/>Revenue Rescue</a>
        <nav><a href="#demo">Demo</a><a href="#workflow">How it works</a><a href="#faq">FAQ</a></nav>
        <a className="login" href="/dashboard">Dashboard <ArrowUpRight size={16}/></a>
      </header>
      <main>
        <section className="hero wrap">
          <div>
            <h1>Turn overdue<br/>invoices into<br/><em>paid invoices.</em></h1>
            <p>Find the invoices most likely to be paid, compare offers and send a Razorpay payment link.</p>
            <div className="actions">
              <a className="action" href="#demo" onClick={() => document.querySelector('#demo input, #demo button')?.focus({ preventScroll: true })}>Try the demo <ArrowRight size={16}/></a>
              <a href="#workflow">How it works</a>
            </div>
          </div>
          <OfferDemo/>
        </section>
        <section className="walkthrough wrap" aria-labelledby="walkthrough-title">
          <h2 id="walkthrough-title">See the dashboard in action</h2>
          <video
            aria-labelledby="walkthrough-title"
            controls muted playsInline preload="none"
            width="1920" height="1080"
            poster={poster}
            src={walkthrough}
          >
            <a href={walkthrough}>Watch the silent walkthrough (56 seconds)</a>
          </video>
        </section>
        <section className="workflow" id="workflow">
          <div className="wrap">
            <h2>How it works</h2>
            <div className="steps">{steps.map(([Icon, title, description], i) =>
              <article key={title}>
                <div className="line"><Icon size={16}/><span>0{i+1}</span></div>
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
            <details><summary>Who can open the dashboard?</summary><p>Anyone can explore the sample invoices, ask DeepSeek questions and preview payment reminders. Test links move no real money.</p></details>
          </div>
        </section>
      </main>
      <footer className="wrap line"><a className="brand" href="/"><img src="/favicon.svg?v=3" alt="" width="30"/>Revenue Rescue</a>
        <a href="#demo">Try the demo <ArrowUpRight size={16}/></a>
      </footer>
    </div>
  )
}
