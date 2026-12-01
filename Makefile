.PHONY: up down logs test

up:
	docker compose up -d --build --wait

down:
	docker compose down

logs:
	docker compose logs -f

test:
	docker compose --profile test run --rm --build backend-tests
