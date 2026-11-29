# No GM's Needed
IEM 4723 – Information Systems Design

Our project compares NFL RB performance and salaries from the 2020–2025 seasons using MySQL, Docker, and Streamlit.

## Running the Project

1. Clone the repository:
   `git clone https://github.com/cesarv817/No-GM-s-Needed.git`
2. Open the project folder and make sure Docker Desktop is running.
3. Run `docker compose up -d` in the project folder.
4. Open http://localhost:8501 to view the Streamlit dashboard.

The SQL file in the `sql` folder is automatically loaded into MySQL when the database is first created.

## Database

- phpMyAdmin: http://localhost:8802
- Username: `root`
- Password: `class_demo_only_4723` (unless changed in `.env`)

The database contains running back statistics, contracts, and team spending data used for our dashboard.