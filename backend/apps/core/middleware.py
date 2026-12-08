class SecurityHeadersMiddleware:
    """API responses carry financial data: never cache, never sniff, never frame."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault('Cache-Control', 'no-store')
        response.setdefault('X-Content-Type-Options', 'nosniff')
        response.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
        if not request.path.startswith('/api/docs'):
            response.setdefault('Content-Security-Policy', "default-src 'none'; frame-ancestors 'none'")
        return response
