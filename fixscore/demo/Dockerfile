FROM python:3.12-slim
WORKDIR /opt
COPY __init__.py program.py fixtures.py worker.py /opt/demo/
USER 10001:10001
ENTRYPOINT ["python","-B","-m","demo.worker"]
