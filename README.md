# Flask Mini ERP - Enhanced & Production-Ready

A professional-grade Enterprise Resource Planning (ERP) system built with Flask, designed for production deployment with modular architecture, comprehensive error handling, and security best practices.

## 🌟 Key Enhancements

This enhanced version includes significant improvements over the original:

### Architecture & Code Quality
- ✅ Modular blueprint-based architecture
- ✅ Separation of concerns (routes, database, auth, errors)
- ✅ Configuration management with environment variables
- ✅ Comprehensive error handling and custom exceptions
- ✅ Proper logging system with file rotation
- ✅ Type hints and documentation

### Security
- ✅ Enhanced password hashing
- ✅ Role-based access control (RBAC)
- ✅ Audit logging for all actions
- ✅ Security headers on all responses
- ✅ SQL injection prevention (parameterized queries)
- ✅ Secure session management
- ✅ Input validation on all endpoints

### Production Readiness
- ✅ WSGI compliance (Gunicorn/uWSGI ready)
- ✅ Docker & Docker Compose support
- ✅ PostgreSQL support for production
- ✅ Health check endpoint
- ✅ Structured logging
- ✅ Error tracking integration (Sentry)
- ✅ Rate limiting support

### Database
- ✅ Audit logging table for tracking changes
- ✅ Soft delete support (is_active flags)
- ✅ Proper foreign key relationships
- ✅ Updated_at timestamps
- ✅ Enhanced schema with SKU tracking

### Development Experience
- ✅ Environment-based configuration
- ✅ Comprehensive documentation
- ✅ Docker Compose for easy setup
- ✅ Multiple deployment guides
- ✅ Example configurations

## 🚀 Quick Start

### Docker Compose (Easiest)

```bash
# Clone and navigate to directory
cd flask_mini_erp_enhanced

# Start with Docker Compose
docker-compose up --build

# Access application
# App: http://localhost:5000
# DB Admin: http://localhost:8080
```

### Local Development

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env

# Run application
python app.py

# Access at http://localhost:5000
```

## 📖 Features

### Core Modules

1. **Authentication & Authorization**
   - User registration and login
   - Role-based access control
   - Session management
   - Audit logging

2. **Dashboard**
   - Key metrics and KPIs
   - Low stock alerts
   - Recent orders
   - Department statistics

3. **Employee Management**
   - Add, edit, delete employees
   - Department tracking
   - Salary management
   - Search and filtering

4. **Inventory Management**
   - Product catalog with categories
   - Stock level monitoring
   - Supplier tracking
   - SKU management
   - Low stock alerts

5. **Order Management**
   - Place orders with stock validation
   - Order status tracking
   - Automatic inventory updates
   - Order cancellation
   - User-specific order history

6. **User Management** (Admin only)
   - Create and manage accounts
   - Role assignment
   - User activation/deactivation
   - Audit trail

7. **Reports & Analytics**
   - Inventory by category
   - Sales performance
   - Top selling products
   - Employee statistics
   - CSV export functionality

## 🔐 Security Features

- **Authentication**: Password hashing with Werkzeug
- **Authorization**: Role-based decorators
- **Audit Logging**: Track all user actions
- **CSRF Protection**: Flask session protection
- **Security Headers**: Modern security standards
- **Input Validation**: Server-side validation
- **SQL Injection Prevention**: Parameterized queries
- **Secure Cookies**: HTTPOnly, Secure, SameSite flags

## 🏗️ Architecture

### Project Structure

```
flask_mini_erp_enhanced/
├── app.py                    # Application factory
├── config.py                 # Configuration management
├── database.py              # Database utilities
├── auth.py                  # Authentication decorators
├── errors.py                # Exception handling
├── logging_config.py        # Logging setup
├── wsgi.py                  # Production WSGI entry
├── routes/                  # Blueprint routes
│   ├── auth_routes.py
│   ├── dashboard_routes.py
│   ├── employee_routes.py
│   ├── inventory_routes.py
│   ├── order_routes.py
│   ├── user_routes.py
│   └── report_routes.py
├── templates/               # HTML templates
├── static/                  # CSS, JS, images
├── logs/                    # Application logs
├── tests/                   # Test suite
├── Dockerfile              # Container config
├── docker-compose.yml      # Multi-container setup
├── .env.example            # Environment template
├── requirements.txt        # Dependencies
└── DEPLOYMENT.md           # Deployment guide
```

### Modular Blueprint Design

Each feature is implemented as a separate blueprint with its own routes:
- Cleaner code organization
- Easier to test
- Simple to extend
- Reduced conflicts

## 📊 Database Schema

### Tables

1. **users** - User accounts and authentication
2. **employees** - Employee information
3. **inventory** - Product catalog
4. **orders** - Sales orders
5. **cart** - Shopping cart items
6. **audit_logs** - Action audit trail

### Features

- Soft deletes via `is_active` flag
- Automatic timestamps (`created_at`, `updated_at`)
- Foreign key constraints
- Proper indexing for performance

## 🔧 Configuration

### Environment Variables

```env
FLASK_ENV=production
SECRET_KEY=your-secret-key
DATABASE_URL=postgresql://user:pass@host/db
LOG_LEVEL=WARNING
SESSION_COOKIE_SECURE=true
```

### Configuration Classes

- **DevelopmentConfig**: Full logging, SQLite
- **TestingConfig**: In-memory database
- **ProductionConfig**: PostgreSQL, minimal logging

## 📦 Dependencies

### Core
- Flask 3.0.0
- Werkzeug 3.0.1 (security)
- Flask-CORS (API support)

### Production
- Gunicorn (WSGI server)
- psycopg2-binary (PostgreSQL)
- python-dotenv (configuration)

### Monitoring
- Sentry-sdk (error tracking)
- Flask-Limiter (rate limiting)

### Development
- pytest (testing)
- black (code formatting)
- flake8 (linting)

## 🚀 Deployment Options

### 1. Docker (Recommended)

```bash
docker build -t erp-app .
docker run -p 8000:8000 erp-app
```

### 2. Gunicorn

```bash
gunicorn --bind 0.0.0.0:8000 --workers 4 wsgi:app
```

### 3. Systemd (Linux)

Create service file and enable auto-start.

### 4. Cloud Platforms

Supports deployment to:
- Heroku
- AWS (EC2, Lightsail)
- Google Cloud
- Azure App Service
- DigitalOcean

See [DEPLOYMENT.md](DEPLOYMENT.md) for detailed instructions.

## 🔒 Default Credentials

| Role | Username | Password |
|------|----------|----------|
| Admin | admin | admin123 |
| Employee | employee | emp123 |
| User | user | user123 |

⚠️ **Change immediately in production!**

## 🧪 Testing

```bash
# Run all tests
pytest

# With coverage report
pytest --cov=.

# Specific test file
pytest tests/test_auth.py
```

## 📝 Logging

Logs are stored in `logs/` directory:

```
logs/
├── erp_application.log    # All logs
└── erp_errors.log        # Errors only
```

Files rotate at 10MB with 10 backups kept.

## 🔄 API Endpoints

### Authentication
- `POST /login` - User login
- `POST /signup` - User registration
- `GET /logout` - Logout
- `GET /profile` - User profile
- `POST /profile/update` - Update profile

### Dashboard
- `GET /dashboard` - Main dashboard

### Employees
- `GET /employees/` - List employees
- `GET /employees/add` - Add form
- `POST /employees/add` - Create employee
- `GET /employees/<id>/edit` - Edit form
- `POST /employees/<id>/edit` - Update employee
- `POST /employees/<id>/delete` - Delete employee

### Inventory
- `GET /inventory/` - List products
- `GET /inventory/add` - Add form
- `POST /inventory/add` - Create product
- `GET /inventory/<id>/edit` - Edit form
- `POST /inventory/<id>/edit` - Update product
- `POST /inventory/<id>/delete` - Delete product

### Orders
- `GET /orders/` - List orders
- `GET /orders/add` - Place order form
- `POST /orders/add` - Create order
- `POST /orders/<id>/update-status` - Update status
- `POST /orders/<id>/cancel` - Cancel order

### Users (Admin only)
- `GET /users/` - List users
- `GET /users/add` - Add user form
- `POST /users/add` - Create user
- `GET /users/<id>/edit` - Edit form
- `POST /users/<id>/edit` - Update user
- `POST /users/<id>/delete` - Delete user

### Reports
- `GET /reports/` - Reports dashboard
- `GET /reports/export/<type>` - Export CSV

## 🛠️ Development Tips

### Adding a New Feature

1. Create new route file in `routes/`
2. Define blueprint with routes
3. Register in app.py
4. Create template in `templates/`
5. Add to navigation
6. Write tests

Example:
```python
# routes/new_feature_routes.py
from flask import Blueprint
feature_bp = Blueprint('feature', __name__)

@feature_bp.route('/feature')
def feature_view():
    return render_template('feature.html')

# In app.py
app.register_blueprint(feature_bp)
```

### Extending Database

1. Modify schema in `database.py`
2. Update `_create_tables()` function
3. Delete database file to reinitialize
4. Restart application

## 📊 Performance Optimization

- Database query optimization
- Connection pooling for PostgreSQL
- Static file caching
- Gzip compression support
- Rate limiting on endpoints
- Log rotation to prevent disk issues

## 🔍 Monitoring & Maintenance

### Health Check
```bash
curl http://localhost:8000/health
```

### Logs
```bash
tail -f logs/erp_application.log
tail -f logs/erp_errors.log
```

### Database Backup
```bash
pg_dump erp_db > backup.sql
psql erp_db < backup.sql
```

## 🐛 Troubleshooting

### "Database locked" error
- Close all connections
- Restart application

### "Port already in use"
```bash
# Use different port
flask run --port 5001
```

### Import errors
```bash
pip install -r requirements.txt --force-reinstall
```

### Template not found
- Check template file exists
- Verify filename matches route
- Check templates/ directory

## 📚 Learning Resources

- [Flask Documentation](https://flask.palletsprojects.com/)
- [SQLite Guide](https://www.sqlite.org/docs.html)
- [PostgreSQL Docs](https://www.postgresql.org/docs/)
- [Gunicorn Documentation](https://gunicorn.org/)
- [Docker Tutorial](https://docs.docker.com/get-started/)

## 📄 License

Educational use. Freely modifiable.

## 🎓 Educational Value

Perfect for learning:
- Full-stack web development
- Security best practices
- Database design
- Authentication systems
- Production deployment
- Docker containerization
- Blueprint architecture
- Error handling
- Logging strategies
- Configuration management

## 📞 Support

For issues and questions:
1. Check DEPLOYMENT.md
2. Review error logs
3. Test with demo accounts
4. Verify dependencies installed

---

**Version**: 2.0.0 (Enhanced & Production-Ready)  
**Python**: 3.8+  
**Flask**: 3.0.0+  
**Database**: SQLite (dev) / PostgreSQL (prod)  
**Deployment**: Docker, Gunicorn, Systemd  
**Last Updated**: February 2026
