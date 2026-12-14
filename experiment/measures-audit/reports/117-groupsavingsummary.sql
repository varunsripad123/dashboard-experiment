select ifnull(cur.display_symbol, sa.currency_code) as currency,
count(sa.id) as totalSavingAccounts, ifnull(sum(sa.account_balance_derived),0) as totalSavings
from m_group topgroup
join m_office o on o.id = topgroup.office_id and o.hierarchy like concat('${currentUserHierarchy}', '%')
join m_group g on g.hierarchy like concat(topgroup.hierarchy, '%')
join m_savings_account sa on sa.group_id = g.id
left join m_currency cur on cur.code = sa.currency_code
where topgroup.id = ${groupId}
and sa.activatedon_date is not null
group by sa.currency_code
