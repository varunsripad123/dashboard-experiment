select pgm.id, pgm.display_name as `name`, sts.enum_message_property as status
 from m_group pgm
 join m_office o on o.id = pgm.office_id
            and o.hierarchy like concat('${currentUserHierarchy}', '%')
 left join r_enum_value sts on sts.enum_name = 'status_enum' and sts.enum_id = pgm.status_enum
 where pgm.staff_id = ${staffId}
