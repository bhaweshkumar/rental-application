# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

New and experienced individual investors evaluating US residential rental
properties.

## Product Purpose

Help investors assess a property's fit using transparent assumptions,
financial estimates, and risks, and record and revisit their decisions.

## Operating Context

The application runs locally. Investors enter property and financial inputs,
review analyses and decisions, and can use advanced tools directly.

## Capabilities and Constraints

- Preserve existing financial formulas, assumptions, units, and workflows.
- Keep personal data and analysis history local.
- Clearly distinguish unavailable data from an empty history.
- Treat estimates as decision support, not guarantees or legal, tax, or
  investment advice.
- Replace Streamlit with a Vue 3 + TypeScript UI. Retain the existing Python
  calculation services and the FastAPI backend.

## Product Principles

- Make the next action clear without restricting advanced users.
- Preserve unsaved work and make persistence failures explicit.
- Distinguish unknown values from explicit zeroes.
- Explain the purpose, inputs, and outputs of analysis tools.

## Accessibility & Inclusion

Target WCAG 2.2 AA and support keyboard operation and responsive layouts.
