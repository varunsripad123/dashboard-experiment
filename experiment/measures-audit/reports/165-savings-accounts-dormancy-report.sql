select cl.display_name as 'Client Display Name',
sa.account_no as 'Account Number',
cl.mobile_no as 'Mobile Number',
@lastdate:=(select IFNULL(max(sat.transaction_date),sa.activatedon_date) 
            from m_savings_account_transaction as sat 
            where sat.is_reversed = 0 
            and sat.transaction_type_enum in (1,2) 
            and sat.savings_account_id = sa.id) as 'Date of Last Activity',
DATEDIFF(now(), @lastdate) as 'Days Since Last Activity'
from m_savings_account as sa 
inner join m_savings_product as sp on (sa.product_id = sp.id and sp.is_dormancy_tracking_active = 1) 
left join m_client as cl on sa.client_id = cl.id 
where sa.sub_status_enum = ${subStatus}
and cl.office_id = ${officeId}
