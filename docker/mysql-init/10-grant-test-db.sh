#!/bin/bash
# Cho phep user ung dung tao/xoa database "test_*" de Django chay test tu dong.
# Chi chay lan dau khi volume MySQL con trong.
mysql -uroot -p"${MYSQL_ROOT_PASSWORD}" -e "GRANT ALL PRIVILEGES ON \`test\_%\`.* TO '${MYSQL_USER}'@'%'; FLUSH PRIVILEGES;"
