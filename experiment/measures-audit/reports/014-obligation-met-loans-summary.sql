select concat(repeat("..",   
   ((LENGTH(ounder.`hierarchy`) - LENGTH(REPLACE(ounder.`hierarchy`, '.', '')) - 1))), ounder.`name`) as "Office/Branch",
ifnull(cur.display_symbol, l.currency_code) as Currency,
count(distinct(c.id)) as "No. of Clients",
count(distinct(l.id)) as "No. of Loans",
sum(l.principal_amount) as "Total Loan Amount", 
sum(l.principal_repaid_derived) as "Total Principal Repaid",
sum(l.interest_repaid_derived) as "Total Interest Repaid",
sum(l.fee_charges_repaid_derived) as "Total Fees Repaid",
sum(l.penalty_charges_repaid_derived) as "Total Penalties Repaid",
sum(l.interest_waived_derived) as "Total Interest Waived",
sum(l.fee_charges_waived_derived) as "Total Fees Waived",
sum(l.penalty_charges_waived_derived) as "Total Penalties Waived"

from m_office o 
join m_office ounder on ounder.hierarchy like concat(o.hierarchy, '%')
and ounder.hierarchy like concat('${currentUserHierarchy}', '%')
join m_client c on c.office_id = ounder.id
join m_loan l on l.client_id = c.id
join m_product_loan pl on pl.id = l.product_id
left join m_staff lo on lo.id = l.loan_officer_id
left join m_currency cur on cur.code = l.currency_code
left join m_fund f on f.id = l.fund_id
where o.id = ${officeId}
and (l.currency_code = "${currencyId}" or "-1" = "${currencyId}")
and (l.product_id = "${loanProductId}" or "-1" = "${loanProductId}")
and (ifnull(l.loan_officer_id, -10) = "${loanOfficerId}" or "-1" = "${loanOfficerId}")
and (ifnull(l.fund_id, -10) = ${fundId} or -1 = ${fundId})
and (ifnull(l.loanpurpose_cv_id, -10) = ${loanPurposeId} or -1 = ${loanPurposeId})
and (case
	when ${obligDateType} = 1 then
    l.closedon_date between '${startDate}' and '${endDate}'
	when ${obligDateType} = 2 then
    l.disbursedon_date between '${startDate}' and '${endDate}'
	else 1 = 1
	end)
and l.loan_status_id = 600
group by ounder.hierarchy, ounder.`name`, l.currency_code, cur.display_symbol
order by ounder.hierarchy, l.currency_code
