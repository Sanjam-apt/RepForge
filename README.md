
# RepForge — Personal Gym Workout Tracker

RepForge is a full-stack gym workout tracking application built with Python and Django. It helps users record workouts, monitor strength progression, track personal records, and analyse training performance.

The application was developed as a personal portfolio project to demonstrate Django backend development, relational database design, authentication, data validation, automated testing, and responsive frontend development.

## Features

### User Authentication
- User registration, login, and logout
- Private workout data for each account
- Authenticated access to personal training information

### Exercise Management
- Create, edit, and delete exercises
- Categorise exercises by muscle group and equipment
- Search and filter the exercise library

### Workout Tracking
- Start and finish workout sessions
- Log sets, repetitions, weight, and warm-up status
- Edit and delete sets in active workouts
- View previous completed workouts

### Training Analytics
- Working-set volume calculations
- Estimated one-repetition maximum (Epley formula)
- Previous-workout comparisons
- Exercise-specific personal records
- Weekly workout statistics and training duration

### Visual Progress Tracking
- Interactive training-volume charts
- Estimated strength progression charts
- Exercise-specific progress history
- Responsive dashboard powered by Chart.js

## Technology Stack

**Backend:** Python, Django

**Database:** SQLite (local development)

**Frontend:** HTML, CSS, JavaScript, Django Templates

**Charts:** Chart.js

**Testing:** Django TestCase, coverage.py

**Version Control:** Git and GitHub

## Project Structure

    RepForge/
    ├── accounts/
    ├── config/
    ├── workouts/
    ├── templates/
    ├── static/
    │   ├── css/
    │   └── js/
    ├── manage.py
    ├── requirements.txt
    ├── requirements-dev.txt
    ├── .env.example
    └── README.md

## Local Installation (Windows / PowerShell)

### 1. Clone the repository

    git clone https://github.com/Sanjam-apt/RepForge.git
    cd RepForge

Replace YOUR_USERNAME with the repository owner's GitHub username.

### 2. Create a virtual environment

    py -m venv .venv
    .\.venv\Scripts\Activate.ps1

### 3. Install dependencies

    python -m pip install -r requirements-dev.txt

### 4. Configure environment variables

Copy the example configuration:

    Copy-Item .env.example .env

Open `.env` and replace the placeholder `DJANGO_SECRET_KEY` with a freshly generated secret.

Generate a secret using:

    python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

Keep `DJANGO_ENV=development` for local use.

Never commit `.env` or real credentials to Git.

### 5. Apply database migrations

    python manage.py migrate

### 6. Start the development server

    python manage.py runserver

Open:

    http://127.0.0.1:8000/

Register an account and begin recording workouts.

## Running Automated Tests

Run the complete Django test suite:

    python manage.py test

Run tests with code coverage:

    python -m coverage run manage.py test
    python -m coverage report -m

The project has been developed with automated tests covering authentication, workout operations, data ownership, training calculations, personal records, progression, and database-query performance.

## Security and Data Integrity

RepForge includes:

- Per-user data ownership checks
- Django authentication and CSRF protection
- Validated forms and database constraints
- Restrictions on editing completed workouts
- Transactional workout-set operations
- Environment-based configuration for sensitive settings

## Notes

- SQLite is used for local development.
- SMTP email delivery is not configured for public production use.
- Chart.js is loaded from a CDN and requires an internet connection.
- Production deployment and hosting configuration are separate from local development setup.

## Future Improvements

- Expanded reporting and data exports
- More advanced exercise analytics
- Production database and hosting integration
- Additional accessibility and performance improvements

## Author

Developed as a Python and Django portfolio project.

## License

No open-source license has been granted. All rights are reserved unless a license is added.