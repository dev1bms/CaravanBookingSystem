"""Core middleware."""

from django.conf import settings


class DefaultLanguageMiddleware:
    """Make Arabic the default UI language (build contract: Arabic RTL default).

    Django's ``LocaleMiddleware`` otherwise honours the browser's
    ``Accept-Language`` header and would serve English to English-preferring
    browsers. When the visitor has not explicitly chosen a language (no language
    cookie set by the toggle), neutralise ``Accept-Language`` so LocaleMiddleware
    falls back to ``LANGUAGE_CODE`` (Arabic). The English toggle still works: it
    sets the cookie, which this middleware then leaves untouched.

    Must run BEFORE ``django.middleware.locale.LocaleMiddleware``.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.LANGUAGE_COOKIE_NAME not in request.COOKIES:
            request.META["HTTP_ACCEPT_LANGUAGE"] = settings.LANGUAGE_CODE
        return self.get_response(request)
