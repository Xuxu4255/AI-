import time

import jwt
from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_http_headers

from app.ai.mcp_auth import ISSUER, signing_key

AUDIENCE = 'knowledge-library-writing'


def writing_headers(uid, task_id, mode):
    now = int(time.time())
    token = jwt.encode(dict(sub=str(uid), jti=task_id, mode=mode, iss=ISSUER, aud=AUDIENCE,
                            iat=now, exp=now + 210), signing_key(), algorithm='HS256')
    return {'Authorization': 'Bearer ' + token}


def authorize(edit=False):
    header = get_http_headers(include={'authorization'}).get('authorization', '')
    try:
        scheme, _, token = header.partition(' ')
        if scheme.lower() != 'bearer':
            raise ValueError()
        claims = jwt.decode(token, signing_key(), algorithms=['HS256'], audience=AUDIENCE,
                            issuer=ISSUER, options={'require': ['sub', 'jti', 'mode', 'iat', 'exp']})
        if edit and claims['mode'] not in ('edit', 'auto'):
            raise ValueError()
    except (ValueError, jwt.InvalidTokenError, RuntimeError):
        raise ToolError('写作工具访问被拒绝') from None
