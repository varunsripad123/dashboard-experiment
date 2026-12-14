SELECT 	COUNT(cl.id) AS count, 
		MONTHNAME(cl.activation_date) AS Months
FROM m_office of 
	LEFT JOIN m_client cl on of.id = cl.office_id
WHERE of.hierarchy like concat((select ino.hierarchy from m_office ino where ino.id = ${officeId}),"%" ) 
	AND (cl.activation_date BETWEEN DATE_SUB(CURDATE(), INTERVAL 12 MONTH) AND DATE(NOW()))
GROUP BY Months
