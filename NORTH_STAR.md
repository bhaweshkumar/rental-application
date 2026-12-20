# Product North Star

## Purpose

Help individual rental investors, especially beginners, make informed decisions
about a property using transparent assumptions, financial estimates, and risks.

The product supports decisions; it does not guarantee returns or replace legal,
tax, or investment advice.

## Primary user and outcome

Individual investors evaluating rental properties are the primary users. The
first experience prioritizes beginners while allowing experienced investors to
work efficiently.

The primary outcome is a decision about a specific property's fit for the
investor's criteria. Comparing properties, learning about rental investing, and
managing an existing portfolio are supporting capabilities.

## North Star metric

**Monthly investors who complete an assessment and record a decision.**

Count an investor once per month when they record at least one of:

- **Pursue**
- **Pass**
- **Investigate further**

For pursue and pass, an assessment must include purchase price, rent, expenses,
and financing details or a cash-purchase choice. For investigate further,
missing inputs are allowed, but the assessment must make those gaps visible.
Track decision types separately so incomplete assessments do not obscure the
overall result.

This metric measures progress toward a decision, not whether the decision was
correct or profitable. The precise required expense and financing fields, event
definitions, and measurement method must be specified before implementation.

## Product direction

- Start local-first; consider a hosted service later.
- Make assumptions, missing information, and estimated risks clear.
- Support an investor's own criteria rather than presenting a verdict as a
  guarantee.
- Keep local usage data on the device. Any future aggregate analytics requires a
  separate user-consent decision.

## Supporting signals and guardrails

- Track pursue, pass, and investigate-further decisions separately.
- Monitor missing inputs and incomplete assessments.
- Assess whether investors understand assumptions and risks.
- Protect financial data and preserve user control over it.
