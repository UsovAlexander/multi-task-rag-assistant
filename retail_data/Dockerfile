FROM python:3.12-slim
WORKDIR /work
COPY *.py config.json hr_schema.json /work/
ENTRYPOINT ["python", "/work/run.py"]
CMD ["build"]
