SELECT 	COUNT(ln.id) AS lcount, 
		MONTHNAME(ln.disbursedon_date) AS Months
FROM m_office of 
	LEFT JOIN m_client cl on of.id = cl.office_id
	LEFT JOIN m_loan ln on cl.id = ln.client_id
WHERE of.hierarchy like concat((select ino.hierarchy from m_office ino where ino.id = ${officeId}),"%" ) 
	AND (ln.disbursedon_date BETWEEN DATE_SUB(CURDATE(), INTERVAL 12 MONTH) AND DATE(NOW()))
GROUP BY Months
