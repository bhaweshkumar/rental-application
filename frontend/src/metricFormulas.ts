// Static words only: the frontend never calculates money (ADR-6). Each sentence is checked against
// backend/app/services/calc/underwriting_service.py, financing_service.py and verdict_service.py;
// update it when those formulas change. Keys are the MetricCard ids rendered in AnalysisStep.
export const METRIC_FORMULAS: Record<string, string> = {
  noi: 'Effective gross income minus annual operating expenses, in dollars per year.',
  cap_rate:
    'NOI divided by the purchase price, times 100, in percent per year. Not available unless the purchase price is above 0.',
  cash_on_cash_return:
    'NOI minus annual debt service, divided by total cash required, times 100, in percent per year. Not available unless total cash required is above 0.',
  dscr:
    'NOI divided by annual debt service, shown as a ratio (x). Not applicable to cash purchases, and not available unless annual debt service is above 0.',
  monthly_cash_flow: 'NOI minus annual debt service, divided by 12, in dollars per month.',
  total_cash_required: 'Down payment plus closing costs plus rent-ready repairs, in dollars, one time.',
  effective_gross_income:
    'Monthly rent plus other monthly income, times 12, times (1 minus vacancy percent divided by 100), in dollars per year.',
  annual_operating_expenses:
    'Your expenses as one yearly figure: the monthly total times 12, the annual total as entered, or the itemized amounts added up with monthly items times 12. Excludes the loan payment, in dollars per year.',
  monthly_payment:
    'The standard loan payment (principal and interest) from the loan amount, annual interest rate, and term in years, in dollars per month. At a 0% rate the loan is divided evenly over the months.',
  annual_debt_service: 'Monthly loan payment times 12, in dollars per year. 0 for cash purchases.',
  loan_amount:
    'When you enter loan-to-value: purchase price times that percent divided by 100. When you enter a down payment: purchase price minus the down payment. In dollars, one time. 0 for cash purchases.',
  down_payment:
    'The amount you entered, or, when you enter loan-to-value, the purchase price minus the loan amount, in dollars, one time. The full purchase price for cash purchases.',
  closing_costs: 'Purchase price times the closing cost percent divided by 100, in dollars, one time.',
  // Phase 8 Flip (spec "Financial Constraints"); the engine in backend/app/services/calc/flip_service.py is the source of truth.
  flip_net_profit:
    'ARV minus selling costs minus all-in cost, in dollars. All-in cost is the purchase price plus closing costs, total rehab, holding costs and financing costs (points plus interest). Selling costs are ARV times the selling cost percent divided by 100.',
  flip_roi:
    'Net profit divided by total cash needed, times 100, in percent over the whole hold. Not available when total cash needed is 0 or less.',
  flip_annualized_roi: 'ROI times 12 divided by hold months, in percent per year. Simple annualized, not compounded.',
  flip_max_allowable_offer: 'ARV times the max allowable offer percent divided by 100, minus total rehab, in dollars.',
  flip_total_cash_needed:
    'All-in cost minus the hard-money loan, in dollars. The loan covers the purchase price only; rehab, closing and holding costs are paid in cash.',
  flip_hold_months: 'The number of months you plan to hold the property before selling. Holding costs and loan interest accrue for each month.',
  // Phase 9 Wholesale (spec "Financial Constraints"); backend/app/services/calc/wholesale_service.py is the source of truth.
  wh_assignment_fee: 'The assignment fee you entered, in dollars. It is what the end buyer pays you on top of the contract price.',
  wh_end_buyer_mao:
    'ARV times the end-buyer target percent divided by 100, minus the repair estimate, in dollars. The most an end buyer can pay under the target rule.',
  wh_spread:
    'End-buyer maximum offer minus the contract price, in dollars. The fee fits when the spread is at least the assignment fee.',
  wh_net_profit: 'Assignment fee minus marketing cost minus closing costs, in dollars. Earnest money is not counted as a cost.',
  wh_end_buyer_profit:
    'ARV minus the end-buyer price (contract price plus assignment fee) minus the repair estimate, in dollars. It is before the buyer\'s own holding and selling costs.',
  // Phase 11 STR (spec "Financial Constraints"); backend/app/services/calc/str_service.py is the source of truth.
  str_monthly_cash_flow: 'NOI minus annual debt service, divided by 12, in dollars per month. Debt service is 0 for a cash purchase.',
  str_revenue:
    'For each month, ADR times the nights in the month times occupancy divided by 100, added up over a 365-night year, in dollars per year. A blank month uses the flat ADR or occupancy.',
  str_break_even:
    'Fixed costs plus annual debt service, divided by what each booked night contributes (ADR after the percent fees, minus cleaning per night of stay), divided by 365, times 100, in percent. Not available when a night contributes 0 or less.',
  str_cash_on_cash:
    'NOI minus annual debt service, divided by total cash needed, times 100, in percent per year. Total cash needed is the down payment (the price for cash) plus closing costs plus furnishing. Not available unless it is above 0.',
  str_cap_rate: 'NOI divided by the purchase price, times 100, in percent per year. NOI is revenue minus operating expenses.',
  str_dscr: 'NOI divided by annual debt service, shown as a ratio (x). Not applicable to cash purchases.',
  // Phase 18 Multifamily (spec "Financial Constraints"); backend/app/services/calc/multifamily_service.py is the source of truth.
  mf_monthly_cash_flow: 'NOI minus annual debt service, divided by 12, in dollars per month. Debt service is 0 for a cash purchase.',
  mf_noi: 'Effective gross income minus operating expenses, in dollars per year. Effective gross income is gross potential rent minus vacancy loss plus other income.',
  mf_cap_rate: 'NOI divided by the purchase price, times 100, in percent per year.',
  mf_cash_on_cash: 'NOI minus annual debt service, divided by total cash needed, times 100, in percent per year. Total cash needed is the down payment (the price for cash) plus closing costs. Not available unless it is above 0.',
  mf_dscr: 'NOI divided by annual debt service, shown as a ratio (x). Not applicable to cash purchases.',
  mf_break_even: 'Operating expenses plus annual debt service, divided by gross potential rent plus other income, times 100, in percent of full occupancy.',
  mf_price_per_unit: 'Purchase price divided by the number of units, in dollars per unit.',
  mf_noi_per_unit: 'NOI divided by the number of units, in dollars per unit per year.',
  mf_grm: 'Purchase price divided by gross potential rent (12 times the monthly rent of every unit), shown as a ratio (x).',
  mf_expense_ratio: 'Operating expenses divided by effective gross income, times 100, in percent.',
}

export const ESTIMATE_NOTE = 'These are estimates for decision support, not guaranteed returns or advice.'
