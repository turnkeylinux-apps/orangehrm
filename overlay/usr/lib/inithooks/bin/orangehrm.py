#!/usr/bin/python3
"""Set OrangeHRM admin password

Option:
    --pass=     unless provided, will ask interactively
    --email=    administrator work and sender address

"""

import sys
import getopt
import hashlib
import os

from libinithooks.dialog_wrapper import Dialog
from libinithooks.onboarding import valid_email
from mysqlconf import MySQL

def usage(s=None):
    if s:
        print("Error:", s, file=sys.stderr)
    print("Syntax: %s [options]" % sys.argv[0], file=sys.stderr)
    print(__doc__, file=sys.stderr)
    sys.exit(1)

def main():
    try:
        opts, args = getopt.gnu_getopt(sys.argv[1:], "h",
                                       ['help', 'pass=', 'email='])
    except getopt.GetoptError as e:
        usage(e)

    password = ""
    email = ""
    for opt, val in opts:
        if opt in ('-h', '--help'):
            usage()
        elif opt == '--pass':
            password = val
        elif opt == '--email':
            email = val

    if email and (len(email) > 50 or not valid_email(email)):
        usage('email is not valid')

    if not password:
        d = Dialog('TurnKey Linux - First boot configuration')
        password = d.get_password(
            "OrangeHRM Password",
            "Enter new password for the OrangeHRM 'admin' account.",
            min_complexity=4)

    if not email and sys.stdin.isatty() and not os.environ.get('_TURNKEY_RECONFIGURE'):
        d = Dialog('TurnKey Linux - First boot configuration')
        while True:
            email = d.get_email(
                'OrangeHRM administrator email',
                'Enter the administrator work email for password recovery and app email.')
            if len(email) <= 50 and valid_email(email):
                break
            d.error('Enter a valid email address of at most 50 characters.')

    hash = hashlib.md5(password.encode('utf8')).hexdigest()

    m = MySQL()
    m.execute('UPDATE orangehrm.ohrm_user SET user_password=%s WHERE user_name=\"admin\";', (hash,))
    m.execute(
        'UPDATE orangehrm.hs_hr_config SET value=%s WHERE name=%s;',
        ('off', 'auth.password_policy.enforce_password_strength'),
    )
    if email and not os.environ.get('_TURNKEY_RECONFIGURE'):
        # Replace only the exact placeholder configuration made during the
        # unattended first boot, while the admin address is still its seed.
        m.execute(
            'UPDATE orangehrm.ohrm_email_configuration c '
            'JOIN orangehrm.ohrm_user u ON u.user_name="admin" '
            'JOIN orangehrm.hs_hr_employee e ON e.emp_number=u.emp_number '
            'SET c.sent_as=%s, e.emp_work_email=%s '
            'WHERE c.sent_as="admin@example.com" AND c.mail_type="smtp" '
            'AND c.smtp_host="127.0.0.1" AND c.smtp_port=25 '
            'AND c.smtp_auth_type="none" AND c.smtp_security_type="none" '
            'AND c.smtp_username IS NULL AND c.smtp_password IS NULL '
            'AND e.emp_work_email="admin@example.com";',
            (email, email))
        m.execute(
            'UPDATE orangehrm.hs_hr_employee SET emp_work_email=%s '
            'WHERE emp_number=(SELECT emp_number FROM orangehrm.ohrm_user WHERE user_name="admin") '
            'AND (emp_work_email IS NULL OR emp_work_email="" OR emp_work_email="admin@example.com");',
            (email,))
        m.execute(
            'INSERT INTO orangehrm.ohrm_email_configuration '
            '(mail_type, sent_as, smtp_host, smtp_port, smtp_auth_type, smtp_security_type) '
            'SELECT "smtp", %s, "127.0.0.1", 25, "none", "none" '
            'WHERE NOT EXISTS (SELECT 1 FROM orangehrm.ohrm_email_configuration);',
            (email,))


if __name__ == "__main__":
    main()
