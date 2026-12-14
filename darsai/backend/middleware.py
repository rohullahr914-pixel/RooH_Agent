from starlette.responses import JSONResponse


class BodyLimit:
    """Bound JSON bodies even when Content-Length is missing or dishonest."""
    def __init__(self, app, limit=16000):
        self.app = app
        self.limit = limit

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope['method'] not in {'POST', 'PUT', 'PATCH'}:
            await self.app(scope, receive, send)
            return
        body = bytearray()
        while True:
            event = await receive()
            if event['type'] == 'http.disconnect':
                return
            chunk = event.get('body', b'')
            if len(body) + len(chunk) > self.limit:
                await JSONResponse({'detail': 'Request too large'}, status_code=413)(scope, receive, send)
                return
            body.extend(chunk)
            if not event.get('more_body', False):
                break
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {'type': 'http.request', 'body': bytes(body), 'more_body': False}
            return await receive()

        await self.app(scope, replay, send)
