FROM python:3.12-slim
WORKDIR /work
COPY requirements.txt /work/
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py config.json /work/
ENTRYPOINT ["python", "/work/generate.py"]
CMD ["--output", "/work/output/generated"]
