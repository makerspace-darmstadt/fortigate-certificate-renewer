ARG PYTHON_VERSION=3.12-alpine

# Stage 1: Base image with Poetry
FROM python:${PYTHON_VERSION} as base-stage

# Install dependencies and poetry
ENV POETRY_HOME="/opt/poetry"
RUN apk add --no-cache curl gcc libc-dev libffi-dev
RUN curl -sSL https://install.python-poetry.org | python3 -

# Stage 2: Install Python dependencies
FROM base-stage as dependencies-stage

ENV PATH="$POETRY_HOME/bin:$PATH"

# Copy poetry requirement files
WORKDIR /app
ADD pyproject.toml poetry.lock /app/

# Install Python dependencies
RUN poetry config virtualenvs.in-project true # Make sure that the virtualenv is created in the project directory
RUN poetry install --no-ansi --only main --no-root

# Stage 3: Final image
FROM python:${PYTHON_VERSION}
ARG PACKAGE_VERSION=development

# Install required packages
RUN apk add --no-cache poppler-utils

# Copy the virtualenv from the dependencies stage
COPY --from=dependencies-stage /app/.venv /app/.venv

# Add required files
ADD ./fortinet_cert_renewer /app/fortinet_cert_renewer
ADD ./docker/entrypoint.sh /app/entrypoint.sh

# Set the working directory
WORKDIR /app

# Set user and group
RUN addgroup -g 1000 app && \
    adduser --shell /sbin/nologin --disabled-password --no-create-home --uid 1000 --ingroup app app && \
    chown -R app:app /app && \
    chmod +x /app/entrypoint.sh

USER app

ENV APP_VERSION=${PACKAGE_VERSION}
ENV PATH="/app:/app/.venv/bin:$PATH"
ENV PYTHONPATH "${PYTHONPATH}:/app/src"
ENV RENEWAL_DOMAIN="vpn.makerspace-darmstadt.de"
ENV LE_CONTACT_MAIL="it@makerspace-darmstadt.de"
ENV CERTBOT_BASE_PATH="/app/certbot"

ENTRYPOINT [ "entrypoint.sh" ]
CMD ["python", "-m", "fortinet_cert_renewer.renew"]
