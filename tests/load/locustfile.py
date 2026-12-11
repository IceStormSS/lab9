from locust import HttpUser, between, task


class ShopUser(HttpUser):
    wait_time = between(1, 3)

    @task(5)
    def catalog(self):
        self.client.get('/shop?sort=price_asc&page=1')

    @task(3)
    def product(self):
        self.client.get('/product/1')

    @task(1)
    def api_products(self):
        self.client.get('/api/v1/products')

    @task(1)
    def health(self):
        self.client.get('/health')
