import os

from locust import HttpUser, task, between
from locust.exception import StopUser


class SupplierUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        response = self.client.get("/api/csrf")

        if response.status_code != 200:
            raise StopUser()

        csrf = response.json()["csrf"]

        with self.client.post(
            "/login",
            data={
                "csrf": csrf,
                "email": os.environ["LOCUST_EMAIL"],
                "password": os.environ["LOCUST_PASSWORD"]
            },
            allow_redirects=False,
            catch_response=True
        ) as response:
            success = (
                response.status_code == 302
                and response.headers.get("Location", "").endswith("/dashboard")
            )
            if success:
                response.success()
            else:
                response.failure("Authentication failed")

        if not success:
            raise StopUser()

    def check_endpoint(self, path):
        with self.client.get(
            path,
            allow_redirects=False,
            catch_response=True
        ) as response:
            if response.status_code != 200:
                response.failure(
                    f"Unexpected HTTP {response.status_code}"
                )

    @task(3)
    def dashboard(self):
        self.check_endpoint("/dashboard")

    @task(2)
    def suppliers(self):
        self.check_endpoint("/api/suppliers")

    @task(2)
    def history(self):
        self.check_endpoint("/api/history")

    @task(1)
    def monitoring(self):
        self.check_endpoint("/monitor")

    @task(1)
    def analysis(self):
        self.check_endpoint("/analysis")
