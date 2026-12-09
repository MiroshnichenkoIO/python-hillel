from django.core.cache import cache


class CacheService:
    @staticmethod
    def set_value(key, value, timeout=300):
        cache.set(key, value, timeout)
        return True

    @staticmethod
    def get_value(key, default=None):
        return cache.get(key, default)

    @staticmethod
    def add_value(key, value, timeout=300):
        return cache.add(key, value, timeout)
