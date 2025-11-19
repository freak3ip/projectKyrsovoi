from app import create_app, db
from app.models import User

app = create_app()

with app.app_context():
    #Создаем администратора
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(username='admin', email='admin@volleyball.ru', role='admin')
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()
        print('Администратор создан: admin / admin123')
    else:
        print('Администратор уже существует')

    # Создаем тестового менеджера
    manager = User.query.filter_by(username='manager').first()
    if not manager:
        manager = User(username='manager', email='manager@volleyball.ru', role='manager')
        manager.set_password('manager123')
        db.session.add(manager)
        db.session.commit()
        print('Менеджер создан: manager / manager123')

    print('Пользователи созданы успешно!')