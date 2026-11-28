from locust import HttpUser, between, task


class TaskUser(HttpUser):
    wait_time = between(1, 2)

    @task
    def create_and_list(self):
        self.client.post("/tasks", json={"title": "Locust practice task"})
        self.client.get("/tasks")
