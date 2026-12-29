# Examination Management Portal

A role-based Flask web application for managing courses, examinations, rubric-based evaluations, exam slot bookings, and scorecards.

## Features

- **Authentication & RBAC:** Session login, registration, account approval/activation controls, and role guards for `admin`, `examiner`, and `student`.
- **Admin Dashboard:** Create/manage courses and examinations, attach rubric criteria, toggle user approval/active status, reschedule bookings, publish results, and search records.
- **Examiner Dashboard:** View assigned exams, create/remove slots (respecting capacity and active bookings), and evaluate student bookings with rubric scores or total marks.
- **Student Dashboard:** Browse open slots, prevent duplicate active bookings, cancel before the deadline, and view published scorecards.
- **REST API:** JSON endpoints at `/api/stats` and `/api/examinations` for authenticated users.

## Tech Stack

- Python, Flask, Flask-SQLAlchemy, Flask-Login, Werkzeug
- SQLite (via SQLAlchemy)
- Jinja2 HTML templates

## Setup & Run

1. Clone the repository and enter the project folder:
   ```bash
   git clone [https://github.com/Shivesh-18/examination-management-portal.git](https://github.com/Shivesh-18/examination-management-portal.git)
   cd examination-management-portal