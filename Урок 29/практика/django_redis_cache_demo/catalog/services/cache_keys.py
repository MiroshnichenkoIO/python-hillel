class CacheKeys:
    PRODUCT_LIST = 'catalog:products:list'
    CATEGORY_LIST = 'catalog:categories:list'

    @staticmethod
    def product_detail(product_id):
        return f"catalog:products:detail:{product_id}"

    @staticmethod
    def category_detail(category_id):
        return f"catalog:categories:detail:{category_id}"

    @staticmethod
    def products_by_category(category_id):
        return f"catalog:products:category:{category_id}"
