select 
concat(repeat("..",   
   ((LENGTH(ounder.`hierarchy`) - LENGTH(REPLACE(ounder.`hierarchy`, '.', '')) - 1))), ounder.`name`) as "Office/Branch",
 

ifnull(f.`name`, '-') as Fund,  ifnull(cur.display_symbol, l.currency_code) as Currency, round(sum(l.principal_amount), 4) as disbursed_amount
from m_office o


join m_office ounder on ounder.hierarchy like concat(o.hierarchy, '%')
and ounder.hierarchy like concat('${currentUserHierarchy}', '%')
join m_client c 

on c.office_id = ounder.id
join m_loan l on l.client_id = c.id
join m_currency cur on cur.`code` = l.currency_code
left join m_fund f on f.id = l.fund_id


where disbursedon_date between '${startDate}' and '${endDate}'
and o.id = ${officeId}
and (ifnull(l.fund_id, -10) = ${fundId} or -1 = ${fundId})
and 

(l.currency_code = '${currencyId}' or '-1' = '${currencyId}')
group by ounder.`name`,  ifnull(f.`name`, '-') , ifnull(cur.display_symbol, 

l.currency_code)
order by ounder.`name`,  ifnull(f.`name`, '-') , ifnull(cur.display_symbol, l.currency_code)
