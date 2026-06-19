FROM python:3.11

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

RUN python setup.py

EXPOSE 7860

CMD ["gunicorn", "--bind", "0.0.0.0:7860", "server:app"]