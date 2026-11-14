"""What the app knows of a request, for a view's context: the user, the viewer's language, the request's id."""

import logging

logger = logging.getLogger("dash_cockpit")

#: The longest locale and request id taken.
MAX_TEXT = 200


def deployment() -> dict[str, object]:
    """Return the request's ``user``, ``locale`` and ``request_id``, each only when known.

    - ``user``: ``flask.g.cockpit_user``, set by the deployment's auth middleware;
    - ``locale``: the best language of the ``Accept-Language`` header;
    - ``request_id``: the ``X-Request-ID`` header, else ``flask.g.cockpit_request_id``.

    Read defensively: outside a request, or on any failure, the keys are left out.
    """
    try:
        from flask import g, has_request_context, request

        if not has_request_context():
            return {}
        found: dict[str, object] = {}
        user = getattr(g, "cockpit_user", None)
        if user is not None:
            found["user"] = user
        locale = request.accept_languages.best
        if isinstance(locale, str) and locale:
            found["locale"] = locale[:MAX_TEXT]
        request_id = request.headers.get("X-Request-ID") or getattr(g, "cockpit_request_id", None)
        if isinstance(request_id, str) and request_id:
            found["request_id"] = request_id[:MAX_TEXT]
        return found
    except Exception:  # noqa: BLE001 - the context is optional, never a failure
        logger.exception("the request's context could not be read")
        return {}
