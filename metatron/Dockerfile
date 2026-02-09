FROM python:3.11-slim
WORKDIR /opt/metatron
COPY . /opt/metatron
RUN pip install --no-cache-dir flask requests

# default command; services override in compose
CMD ["python3","/opt/metatron/ollama_service.py"]
