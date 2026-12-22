from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from registrar import provision


class RegistrarTests(unittest.TestCase):
    def test_scoped_idempotent_append(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            name = 'station-' + '0' * 16
            field = b64encode(bytes(64)).decode()
            verifier = '$7$20000$' + field + '$' + field
            acl, users = root / 'acl', root / 'passwords'
            acl.write_text('user original\ntopic readwrite #\n')
            users.write_text('original:old\n')
            for invalid in ['station-01', name+'\ntopic readwrite #', 'demo-station']:
                with self.assertRaises(ValueError):
                    provision(root, invalid, verifier)
            provision(root, name, verifier)
            provision(root, name, verifier)
            self.assertEqual(users.read_text(), 'original:old\n'+name+':'+verifier+'\n')
            self.assertEqual(acl.read_text().count('topic '), 4)
            self.assertIn(f'topic read empolimer/{name}/ack', acl.read_text())
            self.assertEqual(users.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ValueError):
                provision(root, name, verifier.replace('AAA', 'BBB', 1))
