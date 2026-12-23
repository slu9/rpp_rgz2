# ошибка, которая отдаётся клиенту в едином формате с полями error и detail
class AppError(Exception):
    def __init__(self, status_code: int, error: str, detail: str):
        self.status_code = status_code
        self.error = error
        self.detail = detail


def not_found(detail: str) -> AppError:
    return AppError(404, "not_found", detail)


def forbidden(detail: str) -> AppError:
    return AppError(403, "forbidden", detail)


def conflict(detail: str) -> AppError:
    return AppError(409, "invalid_state", detail)


def unprocessable(detail: str) -> AppError:
    return AppError(422, "condition_failed", detail)
