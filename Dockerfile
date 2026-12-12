FROM python:3.11-slim
WORKDIR /wall
COPY . .
ENV PYTHONPATH=/wall/src PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
CMD ["python", "-m", "muraldrive", "serve", "--host", "0.0.0.0"]
