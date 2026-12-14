select awaitinddisbursal.amount-disbursedAmount.amount as amountToBeDisburse, disbursedAmount.amount as disbursedAmount from 
(
SELECT 	COUNT(ln.id) AS noOfLoans, 
			IFNULL(SUM(ln.principal_amount),0) AS amount
FROM 
m_office of
LEFT JOIN m_client cl ON cl.office_id = of.id
LEFT JOIN m_loan ln ON cl.id = ln.client_id
WHERE 
ln.expected_disbursedon_date = DATE(NOW()) AND 
(ln.loan_status_id=200 OR ln.loan_status_id=300) AND
 of.hierarchy like concat((select ino.hierarchy from m_office ino where ino.id = ${officeId}),"%" )
) awaitinddisbursal,
(
SELECT 	COUNT(ltrxn.id) as count, 
			IFNULL(SUM(ltrxn.amount),0) as amount 
FROM 
m_office of
LEFT JOIN m_client cl ON cl.office_id = of.id
LEFT JOIN m_loan ln ON cl.id = ln.client_id
LEFT JOIN m_loan_transaction ltrxn ON ln.id = ltrxn.loan_id
WHERE 
ltrxn.transaction_date = DATE(NOW()) AND 
ltrxn.is_reversed = 0 AND
ltrxn.transaction_type_enum=1 AND
 of.hierarchy like concat((select ino.hierarchy from m_office ino where ino.id = ${officeId}),"%" ) 
) disbursedAmount
