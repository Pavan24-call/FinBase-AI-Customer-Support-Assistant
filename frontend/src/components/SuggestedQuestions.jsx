import React from "react";

const CATEGORIES = [
  {
    title: "Fixed Deposits",
    subtitle: "Interest rates and maturity",
    question: "What is the minimum FD deposit and senior citizen interest rate?",
  },
  {
    title: "UPI & Payments",
    subtitle: "Limits and failed reversals",
    question: "What are the UPI limits after resetting my PIN?",
  },
  {
    title: "Credit Cards",
    subtitle: "Fees and rewards",
    question: "What are the annual fees and cashback benefits on FinBase credit cards?",
  },
  {
    title: "Personal Loans",
    subtitle: "EMI and foreclosure",
    question: "What is the foreclosure charge if I close my personal loan within 18 months?",
  },
  {
    title: "Savings Accounts",
    subtitle: "Balances and charges",
    question: "Is the FinBase savings account a zero balance account?",
  },
  {
    title: "KYC & Security",
    subtitle: "Verification and fraud",
    question: "What documents are accepted for KYC verification?",
  },
];

function SuggestedQuestions({ onSelect, disabled }) {
  return (
    <section className="welcome-panel">
      <h2>How can we help you?</h2>
      <p className="welcome-desc">
        Ask questions about FinBase financial products and policies. Answers are
        grounded directly in our official knowledge-base documents with source citations.
      </p>

      <div className="category-grid">
        {CATEGORIES.map((item) => (
          <button
            key={item.title}
            type="button"
            className="category-card"
            onClick={() => onSelect(item.question)}
            disabled={disabled}
          >
            <span className="category-title">{item.title}</span>
            <span className="category-subtitle">{item.subtitle}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

export default SuggestedQuestions;
