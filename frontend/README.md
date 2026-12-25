# Avyra Frontend

React + TypeScript + Vite local workspace.

~~~bash
npm install
npm run dev
~~~

Default URL: http://127.0.0.1:5173

Build/type-check:

~~~bash
npm run build
~~~

The frontend talks only to the FastAPI backend. Configure VITE_API_BASE_URL in frontend/.env when the API URL differs. Never place API keys or private provider credentials in VITE_* variables.
