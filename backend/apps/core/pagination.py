from rest_framework.pagination import PageNumberPagination


class HoolaarePagination(PageNumberPagination):
    """Pagination uniforme de l'API (?page=…&page_size=…)."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
