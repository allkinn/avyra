# Database URL configuration

AVYRA uses SQLite by default at `data/avyra.db`. The `AVYRA_DATABASE_URL` variable is optional.

An empty variable in the root `.env` is valid and means "use the default SQLite database":

~~~dotenv
AVYRA_DATABASE_URL=
~~~

To configure an explicit SQLAlchemy URL, provide a non-empty value, for example:

~~~dotenv
AVYRA_DATABASE_URL=sqlite:///./data/avyra.db
~~~

For a future PostgreSQL deployment, use a PostgreSQL SQLAlchemy URL and install the matching DB driver. Do not paste credentials into source control.

The backend strips whitespace and falls back to the default when the variable is unset or blank. This prevents an empty string from being passed to SQLAlchemy as a database URL.
