from app import db
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

# Справочник позиций в волейболе
VOLLEYBALL_POSITIONS = [
    ('outside_hitter', 'Доигровщик'),
    ('opposite', 'Диагональный'),
    ('middle_blocker', 'Центральный блокирующий'),
    ('setter', 'Связующий'),
    ('libero', 'Либеро')
]


class Team(db.Model):
    __tablename__ = 'teams'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    city = db.Column(db.String(100))
    coach_name = db.Column(db.String(100))
    founded_year = db.Column(db.Integer)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)

    # Связи
    players = db.relationship('Player', backref='team', lazy=True, cascade='all, delete-orphan')
    home_matches = db.relationship('Match', foreign_keys='Match.home_team_id', backref='home_team', lazy=True)
    away_matches = db.relationship('Match', foreign_keys='Match.away_team_id', backref='away_team', lazy=True)

    def __repr__(self):
        return f'<Team {self.name}>'


class Player(db.Model):
    __tablename__ = 'players'

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    birth_date = db.Column(db.Date)
    position = db.Column(db.String(50))  # Используем английские ключи из VOLLEYBALL_POSITIONS
    height = db.Column(db.Integer)  # Рост в см
    number = db.Column(db.Integer)  # Игровой номер
    is_captain = db.Column(db.Boolean, default=False)

    # Внешний ключ к команде
    team_id = db.Column(db.Integer, db.ForeignKey('teams.id'), nullable=False)

    def get_position_display(self):
        """Возвращает русское название позиции"""
        return dict(VOLLEYBALL_POSITIONS).get(self.position, self.position)

    def __repr__(self):
        return f'<Player {self.full_name}>'


class Match(db.Model):
    __tablename__ = 'matches'

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.DateTime, nullable=False)
    location = db.Column(db.String(200))
    tournament_round = db.Column(db.String(50))

    # Внешние ключи к командам
    home_team_id = db.Column(db.Integer, db.ForeignKey('teams.id'), nullable=False)
    away_team_id = db.Column(db.Integer, db.ForeignKey('teams.id'), nullable=False)

    # Счет по сетам
    home_sets_won = db.Column(db.Integer, default=0)
    away_sets_won = db.Column(db.Integer, default=0)

    # Статус матча
    status = db.Column(db.String(20), default='scheduled')

    # ДОБАВЬТЕ ЭТО ПОЛЕ
    available_tickets = db.Column(db.Integer, default=100)

    def __repr__(self):
        return f'<Match {self.home_team.name} vs {self.away_team.name}>'


class PlayerStats(db.Model):
    __tablename__ = 'player_stats'

    id = db.Column(db.Integer, primary_key=True)

    # Связи
    player_id = db.Column(db.Integer, db.ForeignKey('players.id'), nullable=False)
    match_id = db.Column(db.Integer, db.ForeignKey('matches.id'), nullable=False)

    # Статистика волейболиста
    attacks = db.Column(db.Integer, default=0)  # Атаки
    attack_points = db.Column(db.Integer, default=0)  # Очковые атаки
    blocks = db.Column(db.Integer, default=0)  # Блоки
    aces = db.Column(db.Integer, default=0)  # Подачи на очко (эйсы)
    digs = db.Column(db.Integer, default=0)  # Защита (прием)
    errors = db.Column(db.Integer, default=0)  # Ошибки

    # Связи
    player = db.relationship('Player', backref='stats')
    match = db.relationship('Match', backref='player_stats')

    def efficiency(self):
        """Рассчет эффективности игрока"""
        total_actions = self.attacks + self.blocks + self.aces + self.digs
        if total_actions == 0:
            return 0
        successful_actions = self.attack_points + self.blocks + self.aces + self.digs
        efficiency = ((successful_actions - self.errors) / total_actions) * 100

        # Ограничиваем эффективность 100%
        return min(round(efficiency, 1), 100)


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256))
    role = db.Column(db.String(20), default='user')  # user, manager, admin
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def is_admin(self):
        return self.role == 'admin'

    def is_manager(self):
        return self.role in ['manager', 'admin']

    def __repr__(self):
        return f'<User {self.username}>'


class News(db.Model):
    __tablename__ = 'news'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_published = db.Column(db.Boolean, default=True)

    author = db.relationship('User', backref='news')

    def __repr__(self):
        return f'<News {self.title}>'


class Ticket(db.Model):
    __tablename__ = 'tickets'

    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, db.ForeignKey('matches.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    sector = db.Column(db.String(50), nullable=False)
    row = db.Column(db.Integer, nullable=False)
    seat = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), default='active')
    qr_code_path = db.Column(db.String(200))  # Путь к QR-коду
    ticket_number = db.Column(db.String(20), unique=True)  # Уникальный номер билета
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    match = db.relationship('Match', backref='tickets')
    user = db.relationship('User', backref='tickets')

    def generate_ticket_number(self):
        """Генерация уникального номера билета"""
        import secrets
        return f"T{self.id:06d}{secrets.token_hex(3).upper()}"

    def __repr__(self):
        return f'<Ticket {self.sector}-{self.row}-{self.seat} for match {self.match_id}>'


class PlayerAnalytics(db.Model):
    __tablename__ = 'player_analytics'

    id = db.Column(db.Integer, primary_key=True)
    player_id = db.Column(db.Integer, db.ForeignKey('players.id'), nullable=False)
    match_id = db.Column(db.Integer, db.ForeignKey('matches.id'), nullable=False)

    # Расширенная статистика
    total_points = db.Column(db.Integer, default=0)
    attack_efficiency = db.Column(db.Float, default=0.0)  # Эффективность атаки в %
    serve_efficiency = db.Column(db.Float, default=0.0)  # Эффективность подачи
    reception_efficiency = db.Column(db.Float, default=0.0)  # Эффективность приема
    block_efficiency = db.Column(db.Float, default=0.0)  # Эффективность блока

    # Heat map данные (можно хранить как JSON)
    heatmap_data = db.Column(db.Text)  # JSON с координатами действий

    player = db.relationship('Player', backref='analytics')
    match = db.relationship('Match', backref='player_analytics')

    def calculate_efficiencies(self):
        """Автоматический расчет эффективностей"""
        if self.attacks > 0:
            self.attack_efficiency = round((self.attack_points / self.attacks) * 100, 1)

        # Аналогично для других показателей
        return self


class TeamStats(db.Model):
    __tablename__ = 'team_stats'

    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey('teams.id'), nullable=False)
    match_id = db.Column(db.Integer, db.ForeignKey('matches.id'), nullable=False)

    # Командная статистика
    total_attacks = db.Column(db.Integer, default=0)
    successful_attacks = db.Column(db.Integer, default=0)
    total_blocks = db.Column(db.Integer, default=0)
    successful_blocks = db.Column(db.Integer, default=0)
    total_serves = db.Column(db.Integer, default=0)
    aces = db.Column(db.Integer, default=0)
    errors = db.Column(db.Integer, default=0)

    team = db.relationship('Team', backref='team_stats')
    match = db.relationship('Match', backref='team_stats')


class MatchPrediction(db.Model):
    __tablename__ = 'match_predictions'

    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, db.ForeignKey('matches.id'), nullable=False)

    # Прогнозные данные
    home_win_probability = db.Column(db.Float, default=0.0)
    away_win_probability = db.Column(db.Float, default=0.0)
    predicted_score = db.Column(db.String(20))  # "3:1", "3:2" и т.д.
    confidence = db.Column(db.Float, default=0.0)  # Уверенность прогноза в %

    # Факторы влияния
    home_team_form = db.Column(db.Float, default=0.0)
    away_team_form = db.Column(db.Float, default=0.0)
    head_to_head = db.Column(db.Float, default=0.0)

    match = db.relationship('Match', backref='prediction')