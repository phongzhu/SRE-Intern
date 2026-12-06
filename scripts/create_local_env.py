#!/usr/bin/env python3
"""Create local credentials once. Never print their contents."""
from pathlib import Path
import os
import secrets

root = Path(__file__).resolve().parents[1]
destination = root / '.env'
if destination.exists():
    print('.env already exists. Existing configuration was kept.')
else:
    text = (root / '.env.example').read_text()
    text = text.replace('replace-with-a-generated-local-key', secrets.token_hex(48))
    text = text.replace('replace-with-a-generated-local-password', secrets.token_hex(24))
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as output:
        output.write(text)
    print('Created .env with unique local credentials.')
