import json

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_user, logout_user, current_user, login_required
from app import db, login_manager
from app.models import Team, Player, Match, PlayerStats, News, Ticket, User, VOLLEYBALL_POSITIONS
from app.decorators import manager_required, admin_required, login_required_custom
from datetime import datetime
from app.analytics_utils import VolleyballAnalytics, DataVisualizer
from app.ticket_utils import generate_qr_code, generate_ticket_data, create_ticket_pdf
import re

bp = Blueprint('main', __name__)


# ==================== ПУБЛИЧНЫЕ МАРШРУТЫ ====================

@bp.route('/')
def index():
    """Главная страница - доступна всем"""
    teams_count = Team.query.count()
    players_count = Player.query.count()
    matches_count = Match.query.count()
    completed_matches_count = Match.query.filter_by(status='completed').count()

    # Ближайшие матчи (следующие 5)
    upcoming_matches = Match.query.filter(
        Match.status == 'scheduled',
        Match.date >= datetime.now()
    ).order_by(Match.date.asc()).limit(5).all()

    # Лучшие игроки (по эффективности)
    players_with_stats = Player.query.join(PlayerStats).all()
    top_players = []

    for player in players_with_stats:
        if player.stats:
            avg_efficiency = sum(stat.efficiency() for stat in player.stats) / len(player.stats)
            top_players.append({
                'id': player.id,
                'full_name': player.full_name,
                'number': player.number,
                'team': player.team,
                'position': player.position,
                'avg_efficiency': round(avg_efficiency, 1)
            })

    # Сортируем по эффективности и берем топ-5
    top_players.sort(key=lambda x: x['avg_efficiency'], reverse=True)
    top_players = top_players[:5]

    # Последние новости
    recent_news = News.query.filter_by(is_published=True).order_by(News.created_at.desc()).limit(4).all()

    # Последние матчи для блока "недавние матчи"
    recent_matches = Match.query.order_by(Match.date.desc()).limit(5).all()

    return render_template('index.html',
                           teams_count=teams_count,
                           players_count=players_count,
                           matches_count=matches_count,
                           completed_matches_count=completed_matches_count,
                           upcoming_matches=upcoming_matches,
                           top_players=top_players,
                           recent_news=recent_news,
                           recent_matches=recent_matches)


@bp.route('/standings')
def standings():
    """Турнирная таблица - доступна всем"""
    teams = Team.query.all()
    standings_data = []

    for team in teams:
        home_matches = Match.query.filter_by(home_team_id=team.id, status='completed').all()
        away_matches = Match.query.filter_by(away_team_id=team.id, status='completed').all()
        all_matches = home_matches + away_matches

        matches_played = len(all_matches)
        matches_won = 0
        sets_won = 0
        sets_lost = 0

        for match in home_matches:
            if match.home_sets_won > match.away_sets_won:
                matches_won += 1
            sets_won += match.home_sets_won
            sets_lost += match.away_sets_won

        for match in away_matches:
            if match.away_sets_won > match.home_sets_won:
                matches_won += 1
            sets_won += match.away_sets_won
            sets_lost += match.home_sets_won

        matches_lost = matches_played - matches_won
        points = matches_won * 2

        standings_data.append({
            'team': team,
            'matches_played': matches_played,
            'matches_won': matches_won,
            'matches_lost': matches_lost,
            'sets_won': sets_won,
            'sets_lost': sets_lost,
            'points': points
        })

    standings_data.sort(key=lambda x: x['points'], reverse=True)
    return render_template('standings.html', standings=standings_data)


@bp.route('/teams')
def teams():
    """Список команд с пагинацией"""
    page = request.args.get('page', 1, type=int)
    per_page = 12

    teams_query = Team.query.order_by(Team.name)
    pagination = teams_query.paginate(
        page=page, per_page=per_page, error_out=False
    )

    return render_template('teams.html',
                           teams=pagination.items,
                           pagination=pagination)


@bp.route('/team/<int:team_id>')
def team_detail(team_id):
    """Детали команды - доступны всем"""
    team = Team.query.get_or_404(team_id)
    players = Player.query.filter_by(team_id=team_id).order_by(Player.number).all()
    return render_template('team_detail.html', team=team, players=players)


@bp.route('/matches')
def matches():
    """Список матчей с пагинацией"""
    page = request.args.get('page', 1, type=int)
    per_page = 10

    matches_query = Match.query.order_by(Match.date.desc())
    pagination = matches_query.paginate(
        page=page, per_page=per_page, error_out=False
    )

    return render_template('matches.html',
                           matches=pagination.items,
                           pagination=pagination)


@bp.route('/match/<int:match_id>')
def match_detail(match_id):
    """Детали матча - доступны всем"""
    match = Match.query.get_or_404(match_id)
    return render_template('match_detail.html', match=match, datetime=datetime)


@bp.route('/search')
def search():
    """Поиск по сайту"""
    query = request.args.get('q', '')

    teams = Team.query.filter(Team.name.ilike(f'%{query}%')).all()
    players = Player.query.filter(Player.full_name.ilike(f'%{query}%')).all()
    matches = Match.query.filter(
        db.or_(
            Match.location.ilike(f'%{query}%'),
            Match.tournament_round.ilike(f'%{query}%')
        )
    ).all()

    return render_template('search.html',
                           query=query,
                           teams=teams,
                           players=players,
                           matches=matches)


# ==================== АУТЕНТИФИКАЦИЯ ====================

@bp.route('/login', methods=['GET', 'POST'])
def login():
    """Страница входа"""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        remember = bool(request.form.get('remember'))

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password) and user.is_active:
            login_user(user, remember=remember)
            flash(f'Добро пожаловать, {user.username}!', 'success')

            next_page = request.args.get('next')
            return redirect(next_page or url_for('main.index'))
        else:
            flash('Неверное имя пользователя или пароль', 'error')

    return render_template('login.html')


@bp.route('/register', methods=['GET', 'POST'])
def register():
    """Регистрация нового пользователя"""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        password_confirm = request.form['password_confirm']

        # Валидация
        errors = []

        if User.query.filter_by(username=username).first():
            errors.append('Имя пользователя уже занято')

        if User.query.filter_by(email=email).first():
            errors.append('Email уже используется')

        if password != password_confirm:
            errors.append('Пароли не совпадают')

        if len(password) < 6:
            errors.append('Пароль должен содержать минимум 6 символов')

        if not re.match(r'[^@]+@[^@]+\.[^@]+', email):
            errors.append('Некорректный email')

        if errors:
            for error in errors:
                flash(error, 'error')
        else:
            user = User(username=username, email=email)
            user.set_password(password)

            db.session.add(user)
            db.session.commit()

            flash('Регистрация прошла успешно! Теперь вы можете войти.', 'success')
            return redirect(url_for('main.login'))

    return render_template('register.html')


@bp.route('/logout')
def logout():
    """Выход из системы"""
    logout_user()
    flash('Вы вышли из системы.', 'info')
    return redirect(url_for('main.index'))


# ==================== ПРИВАТНЫЕ МАРШРУТЫ (Менеджер/Админ) ====================

@bp.route('/add_team', methods=['GET', 'POST'])
@manager_required
def add_team():
    """Добавление новой команды - только для менеджеров"""
    if request.method == 'POST':
        try:
            name = request.form['name']
            city = request.form['city']
            coach_name = request.form['coach_name']
            founded_year = request.form['founded_year']

            new_team = Team(
                name=name,
                city=city,
                coach_name=coach_name,
                founded_year=int(founded_year) if founded_year else None
            )

            db.session.add(new_team)
            db.session.commit()

            flash(f'Команда "{name}" успешно добавлена!', 'success')
            return redirect(url_for('main.teams'))

        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при добавлении команды: {str(e)}', 'error')

    return render_template('add_team.html')


@bp.route('/add_player', methods=['GET', 'POST'])
@manager_required
def add_player():
    """Добавление нового игрока - только для менеджеров"""
    if request.method == 'POST':
        try:
            full_name = request.form['full_name']
            team_id = request.form['team_id']
            position = request.form['position']
            number = request.form['number']
            height = request.form['height']
            birth_date = request.form['birth_date']

            new_player = Player(
                full_name=full_name,
                team_id=int(team_id),
                position=position,
                number=int(number),
                height=int(height) if height else None,
                birth_date=datetime.strptime(birth_date, '%Y-%m-%d').date() if birth_date else None
            )

            db.session.add(new_player)
            db.session.commit()

            flash(f'Игрок {full_name} успешно добавлен!', 'success')
            return redirect(url_for('main.team_detail', team_id=team_id))

        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при добавлении игрока: {str(e)}', 'error')

    teams = Team.query.all()
    return render_template('add_player.html', teams=teams, positions=VOLLEYBALL_POSITIONS)


@bp.route('/add_match', methods=['GET', 'POST'])
@manager_required
def add_match():
    """Добавление нового матча - только для менеджеров"""
    if request.method == 'POST':
        try:
            home_team_id = request.form['home_team_id']
            away_team_id = request.form['away_team_id']
            date = request.form['date']
            location = request.form['location']
            tournament_round = request.form['tournament_round']

            new_match = Match(
                home_team_id=int(home_team_id),
                away_team_id=int(away_team_id),
                date=datetime.strptime(date, '%Y-%m-%dT%H:%M'),
                location=location,
                tournament_round=tournament_round
            )

            db.session.add(new_match)
            db.session.commit()

            flash('Матч успешно добавлен!', 'success')
            return redirect(url_for('main.matches'))

        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при добавлении матча: {str(e)}', 'error')

    teams = Team.query.all()
    return render_template('add_match.html', teams=teams)


@bp.route('/match/<int:match_id>/update_score', methods=['GET', 'POST'])
@manager_required
def update_match_score(match_id):
    """Обновление счета матча - только для менеджеров"""
    match = Match.query.get_or_404(match_id)

    if request.method == 'POST':
        try:
            home_sets_won = int(request.form['home_sets_won'])
            away_sets_won = int(request.form['away_sets_won'])
            status = request.form['status']

            if home_sets_won > 5 or away_sets_won > 5:
                flash('Счет не может быть больше 5 сетов!', 'error')
                return redirect(url_for('main.update_match_score', match_id=match_id))

            match.home_sets_won = home_sets_won
            match.away_sets_won = away_sets_won
            match.status = status

            db.session.commit()

            flash('Счет матча успешно обновлен!', 'success')
            return redirect(url_for('main.match_detail', match_id=match_id))

        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при обновлении счета: {str(e)}', 'error')

    return render_template('update_match_score.html', match=match)


@bp.route('/match/<int:match_id>/add_stats', methods=['GET', 'POST'])
@manager_required
def add_player_stats(match_id):
    """Добавление статистики игроков - только для менеджеров"""
    match = Match.query.get_or_404(match_id)

    if request.method == 'POST':
        try:
            home_players = match.home_team.players
            away_players = match.away_team.players
            all_players = home_players + away_players

            for player in all_players:
                player_stat = PlayerStats.query.filter_by(
                    player_id=player.id,
                    match_id=match_id
                ).first()

                if not player_stat:
                    player_stat = PlayerStats(player_id=player.id, match_id=match_id)

                prefix = f'player_{player.id}_'
                player_stat.attacks = int(request.form.get(f'{prefix}attacks', 0))
                player_stat.attack_points = int(request.form.get(f'{prefix}attack_points', 0))
                player_stat.blocks = int(request.form.get(f'{prefix}blocks', 0))
                player_stat.aces = int(request.form.get(f'{prefix}aces', 0))
                player_stat.digs = int(request.form.get(f'{prefix}digs', 0))
                player_stat.errors = int(request.form.get(f'{prefix}errors', 0))

                db.session.add(player_stat)

            db.session.commit()
            flash('Статистика игроков успешно сохранена!', 'success')
            return redirect(url_for('main.match_detail', match_id=match_id))

        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при сохранении статистики: {str(e)}', 'error')

    existing_stats = {stat.player_id: stat for stat in PlayerStats.query.filter_by(match_id=match_id).all()}

    return render_template('add_player_stats.html',
                           match=match,
                           existing_stats=existing_stats)


@bp.route('/player_stats/<int:player_id>')
def player_stats(player_id):
    """Статистика игрока - доступна всем"""
    player = Player.query.get_or_404(player_id)
    stats = PlayerStats.query.filter_by(player_id=player_id).all()

    total_stats = {
        'matches': len(stats),
        'attacks': sum(s.attacks for s in stats),
        'attack_points': sum(s.attack_points for s in stats),
        'blocks': sum(s.blocks for s in stats),
        'aces': sum(s.aces for s in stats),
        'digs': sum(s.digs for s in stats),
        'errors': sum(s.errors for s in stats)
    }

    if total_stats['attacks'] > 0:
        total_stats['attack_success'] = round(total_stats['attack_points'] / total_stats['attacks'] * 100, 1)
    else:
        total_stats['attack_success'] = 0

    return render_template('player_stats.html',
                           player=player,
                           stats=stats,
                           total_stats=total_stats)


# ==================== АДМИНИСТРАТИВНЫЕ МАРШРУТЫ ====================

@bp.route('/admin/users')
@admin_required
def admin_users():
    """Управление пользователями - только для администраторов"""
    users = User.query.all()
    return render_template('admin/users.html', users=users)


@bp.route('/admin/create_user', methods=['GET', 'POST'])
@admin_required
def admin_create_user():
    """Создание пользователя - только для администраторов"""
    if request.method == 'POST':
        try:
            username = request.form['username']
            email = request.form['email']
            password = request.form['password']
            role = request.form['role']

            if User.query.filter_by(username=username).first():
                flash('Имя пользователя уже занято', 'error')
                return redirect(url_for('main.admin_create_user'))

            if User.query.filter_by(email=email).first():
                flash('Email уже используется', 'error')
                return redirect(url_for('main.admin_create_user'))

            user = User(username=username, email=email, role=role)
            user.set_password(password)

            db.session.add(user)
            db.session.commit()

            flash(f'Пользователь {username} успешно создан!', 'success')
            return redirect(url_for('main.admin_users'))

        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при создании пользователя: {str(e)}', 'error')

    return render_template('admin/create_user.html')


# ==================== API МАРШРУТЫ ====================

@bp.route('/api/teams')
def api_teams_list():
    """API для получения списка команд"""
    teams = Team.query.all()
    return jsonify([{
        'id': team.id,
        'name': team.name,
        'city': team.city,
        'coach': team.coach_name,
        'founded_year': team.founded_year,
        'players_count': len(team.players)
    } for team in teams])


@bp.route('/api/matches')
def api_matches_list():
    """API для получения списка матчей"""
    limit = request.args.get('limit', 10, type=int)
    matches = Match.query.order_by(Match.date.desc()).limit(limit).all()

    return jsonify([{
        'id': match.id,
        'home_team': match.home_team.name,
        'away_team': match.away_team.name,
        'date': match.date.isoformat(),
        'location': match.location,
        'score': f"{match.home_sets_won}:{match.away_sets_won}",
        'status': match.status,
        'tournament_round': match.tournament_round
    } for match in matches])


@bp.route('/api/standings')
def api_standings_list():
    """API для турнирной таблицы"""
    teams = Team.query.all()
    standings_data = []

    for team in teams:
        home_matches = Match.query.filter_by(home_team_id=team.id, status='completed').all()
        away_matches = Match.query.filter_by(away_team_id=team.id, status='completed').all()
        all_matches = home_matches + away_matches

        matches_played = len(all_matches)
        matches_won = 0
        sets_won = 0
        sets_lost = 0

        for match in home_matches:
            if match.home_sets_won > match.away_sets_won:
                matches_won += 1
            sets_won += match.home_sets_won
            sets_lost += match.away_sets_won

        for match in away_matches:
            if match.away_sets_won > match.home_sets_won:
                matches_won += 1
            sets_won += match.away_sets_won
            sets_lost += match.home_sets_won

        matches_lost = matches_played - matches_won
        points = matches_won * 2

        standings_data.append({
            'team': team.name,
            'matches_played': matches_played,
            'matches_won': matches_won,
            'matches_lost': matches_lost,
            'sets_won': sets_won,
            'sets_lost': sets_lost,
            'points': points
        })

    standings_data.sort(key=lambda x: x['points'], reverse=True)
    return jsonify(standings_data)


@bp.route('/admin/database')
@admin_required
def admin_database():
    """Просмотр структуры базы данных - только для админов"""
    tables_info = []

    #Получаем информацию о всех таблицах (новый синтаксис)
    from sqlalchemy import inspect
    inspector = inspect(db.engine)
    tables = inspector.get_table_names()

    #Модели для сопоставления
    models = {
        'teams': Team,
        'players': Player,
        'matches': Match,
        'player_stats': PlayerStats,
        'users': User
    }

    for table_name in tables:
        table_info = {
            'name': table_name,
            'columns': [],
            'relationships': []
        }

        #Получаем колонки таблицы
        columns = inspector.get_columns(table_name)
        for column in columns:
            table_info['columns'].append({
                'name': column['name'],
                'type': str(column['type']),
                'nullable': column['nullable'],
                'primary_key': column.get('primary_key', False)
            })

        #Получаем внешние ключи
        foreign_keys = inspector.get_foreign_keys(table_name)
        for fk in foreign_keys:
            table_info['columns'].append({
                'name': f"FK: {fk['referred_table']}.{fk['referred_columns'][0]}",
                'type': 'FOREIGN KEY',
                'nullable': True,
                'primary_key': False
            })

        #Получаем связи из модели (если есть соответствующая модель)
        if table_name in models:
            model = models[table_name]
            for rel_name, relationship in model.__mapper__.relationships.items():
                table_info['relationships'].append({
                    'name': rel_name,
                    'target': relationship.target.name,
                    'direction': str(relationship.direction),
                    'uselist': relationship.uselist
                })

        tables_info.append(table_info)

    return render_template('admin/database.html', tables=tables_info)


# ==================== УДАЛЕНИЕ ДАННЫХ ====================

@bp.route('/team/<int:team_id>/delete', methods=['POST'])
@manager_required
def delete_team(team_id):
    """Удаление команды - только для менеджеров"""
    team = Team.query.get_or_404(team_id)

    try:
        # Проверяем, есть ли связанные данные
        if team.players:
            flash('Нельзя удалить команду с игроками! Сначала удалите всех игроков.', 'error')
            return redirect(url_for('main.team_detail', team_id=team_id))

        if team.home_matches or team.away_matches:
            flash('Нельзя удалить команду с матчами!', 'error')
            return redirect(url_for('main.team_detail', team_id=team_id))

        db.session.delete(team)
        db.session.commit()
        flash(f'Команда "{team.name}" успешно удалена!', 'success')

    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при удалении команды: {str(e)}', 'error')

    return redirect(url_for('main.teams'))


@bp.route('/player/<int:player_id>/delete', methods=['POST'])
@manager_required
def delete_player(player_id):
    """Удаление игрока - только для менеджеров"""
    player = Player.query.get_or_404(player_id)
    team_id = player.team_id

    try:
        # Удаляем статистику игрока
        PlayerStats.query.filter_by(player_id=player_id).delete()

        db.session.delete(player)
        db.session.commit()
        flash(f'Игрок {player.full_name} успешно удален!', 'success')

    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при удалении игрока: {str(e)}', 'error')

    return redirect(url_for('main.team_detail', team_id=team_id))


@bp.route('/match/<int:match_id>/delete', methods=['POST'])
@manager_required
def delete_match(match_id):
    """Удаление матча - только для менеджеров"""
    match = Match.query.get_or_404(match_id)

    try:
        # Удаляем статистику игроков для этого матча
        PlayerStats.query.filter_by(match_id=match_id).delete()

        # Удаляем сам матч
        db.session.delete(match)
        db.session.commit()

        flash('Матч успешно удален!', 'success')

    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при удалении матча: {str(e)}', 'error')

    return redirect(url_for('main.matches'))


@bp.route('/player_stats/<int:stat_id>/delete', methods=['POST'])
@manager_required
def delete_player_stats(stat_id):
    """Удаление статистики игрока - только для менеджеров"""
    stat = PlayerStats.query.get_or_404(stat_id)
    player_id = stat.player_id

    try:
        db.session.delete(stat)
        db.session.commit()
        flash('Статистика успешно удалена!', 'success')

    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при удалении статистики: {str(e)}', 'error')

    return redirect(url_for('main.player_stats', player_id=player_id))


# ==================== НОВОСТИ ====================

@bp.route('/news')
def news_list():
    """Список всех новостей"""
    news = News.query.filter_by(is_published=True).order_by(News.created_at.desc()).all()
    return render_template('news.html', news=news)


@bp.route('/news/<int:news_id>')
def news_detail(news_id):
    """Детальная страница новости"""
    news_item = News.query.get_or_404(news_id)
    return render_template('news_detail.html', news=news_item)


@bp.route('/admin/news/add', methods=['GET', 'POST'])
@admin_required
def add_news():
    """Добавление новости - только для админов"""
    if request.method == 'POST':
        try:
            title = request.form['title']
            content = request.form['content']

            news = News(
                title=title,
                content=content,
                author_id=current_user.id
            )

            db.session.add(news)
            db.session.commit()

            flash('Новость успешно добавлена!', 'success')
            return redirect(url_for('main.news_list'))

        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при добавлении новости: {str(e)}', 'error')

    return render_template('admin/add_news.html')


# ==================== БИЛЕТЫ ====================

@bp.route('/match/<int:match_id>/tickets')
def match_tickets(match_id):
    """Страница покупки билетов на матч"""
    match = Match.query.get_or_404(match_id)

    # ПРАВИЛЬНАЯ проверка, что матч еще не прошел
    if match.date < datetime.now() or match.status == 'completed':
        flash('Матч уже завершен, билеты недоступны', 'error')
        return redirect(url_for('main.match_detail', match_id=match_id))

    # Получаем уже занятые места
    taken_seats = {(t.sector, t.row, t.seat) for t in match.tickets if t.status == 'active'}

    # Считаем текущие билеты пользователя
    current_tickets_count = 0
    if current_user.is_authenticated:
        current_tickets_count = Ticket.query.filter_by(
            user_id=current_user.id,
            status='active'
        ).count()

    return render_template('tickets.html',
                           match=match,
                           taken_seats=taken_seats,
                           current_tickets_count=current_tickets_count)


from app.ticket_utils import generate_qr_code, generate_ticket_data, create_ticket_pdf


@bp.route('/match/<int:match_id>/buy_ticket', methods=['POST'])
@login_required_custom
def buy_ticket(match_id):
    """Покупка билета - только для авторизованных"""
    match = Match.query.get_or_404(match_id)

    # Проверка, что матч еще не прошел
    if match.date < datetime.now() or match.status == 'completed':
        flash('Нельзя купить билет на завершенный матч', 'error')
        return redirect(url_for('main.match_tickets', match_id=match_id))

    try:
        # Проверка лимита билетов
        user_tickets_count = Ticket.query.filter_by(
            user_id=current_user.id,
            status='active'
        ).count()

        if user_tickets_count >= 5:
            flash('❌ Вы не можете купить больше 5 билетов.', 'error')
            return redirect(url_for('main.match_tickets', match_id=match_id))

        # Получение данных из формы
        sector = request.form.get('sector', '').strip()
        row_str = request.form.get('row', '0')
        seat_str = request.form.get('seat', '0')
        price_str = request.form.get('price', '0')
        send_email = request.form.get('send_email', 'false') == 'true'

        # Проверка данных
        if not sector or not row_str or not seat_str or not price_str:
            flash('Ошибка: не все данные билета заполнены', 'error')
            return redirect(url_for('main.match_tickets', match_id=match_id))

        # Преобразование в числа
        try:
            row = int(row_str)
            seat = int(seat_str)
            price = int(price_str)
        except ValueError:
            flash('Ошибка: неверный формат данных', 'error')
            return redirect(url_for('main.match_tickets', match_id=match_id))

        # Проверка корректности значений
        if row <= 0 or seat <= 0 or price <= 0:
            flash('Ошибка: неверные данные билета', 'error')
            return redirect(url_for('main.match_tickets', match_id=match_id))

        # Проверка, что место свободно
        existing_ticket = Ticket.query.filter_by(
            match_id=match_id,
            sector=sector,
            row=row,
            seat=seat,
            status='active'
        ).first()

        if existing_ticket:
            flash('Это место уже занято! Выберите другое.', 'error')
            return redirect(url_for('main.match_tickets', match_id=match_id))

        # Создаем билет
        ticket = Ticket(
            match_id=match_id,
            user_id=current_user.id,
            sector=sector,
            row=row,
            seat=seat,
            price=price
        )

        db.session.add(ticket)
        db.session.flush()  # Получаем ID до коммита

        # Генерируем номер билета и QR-код
        ticket.ticket_number = ticket.generate_ticket_number()

        db.session.commit()

        # Отправляем email если пользователь согласился
        if send_email:
            send_ticket_email(ticket, current_user.email)
            flash('📧 Электронный билет отправлен на вашу почту!', 'success')

        flash(f'✅ Билет успешно приобретен! Номер билета: {ticket.ticket_number}', 'success')
        return redirect(url_for('main.ticket_detail', ticket_id=ticket.id))

    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при покупке билета: {str(e)}', 'error')
        return redirect(url_for('main.match_tickets', match_id=match_id))


def send_ticket_email(ticket, email):
    """Отправка билета по email (заглушка)"""
    # В реальном приложении здесь будет код отправки email
    # через SMTP или почтовый сервис

    print(f"📧 Отправка билета {ticket.ticket_number} на email: {email}")
    print(f"Матч: {ticket.match.home_team.name} vs {ticket.match.away_team.name}")
    print(f"Место: Сектор {ticket.sector}, Ряд {ticket.row}, Место {ticket.seat}")

@bp.route('/my_tickets')
@login_required_custom
def my_tickets():
    """Мои билеты - только активные"""
    tickets = Ticket.query.filter_by(
        user_id=current_user.id,
        status='active'  # ТОЛЬКО активные билеты
    ).order_by(Ticket.created_at.desc()).all()
    return render_template('my_tickets.html', tickets=tickets)


@bp.route('/ticket/<int:ticket_id>')
@login_required_custom
def ticket_detail(ticket_id):
    """Детальная страница билета с QR-кодом"""
    ticket = Ticket.query.get_or_404(ticket_id)

    # Проверяем, что билет принадлежит пользователю или это админ
    if ticket.user_id != current_user.id and not current_user.is_admin():
        flash('У вас нет доступа к этому билету', 'error')
        return redirect(url_for('main.my_tickets'))

    # Генерируем QR-код
    ticket_data = generate_ticket_data(ticket)
    qr_code = generate_qr_code(ticket_data)

    return render_template('ticket_detail.html',
                           ticket=ticket,
                           qr_code=qr_code)


@bp.route('/ticket/<int:ticket_id>/cancel', methods=['POST'])
@login_required_custom
def cancel_ticket(ticket_id):
    """Отмена билета - только для владельца билета"""
    ticket = Ticket.query.get_or_404(ticket_id)

    # Проверяем, что билет принадлежит пользователю
    if ticket.user_id != current_user.id:
        flash('У вас нет прав для отмены этого билета.', 'error')
        return redirect(url_for('main.my_tickets'))

    # Проверяем, что матч еще не начался
    if ticket.match.date < datetime.now():
        flash('Нельзя отменить билет на матч, который уже начался.', 'error')
        return redirect(url_for('main.ticket_detail', ticket_id=ticket_id))

    try:
        # Освобождаем место (увеличиваем доступные билеты)
        if hasattr(ticket.match, 'available_tickets'):
            # Если available_tickets None, устанавливаем в 1, иначе увеличиваем на 1
            if ticket.match.available_tickets is None:
                ticket.match.available_tickets = 1
            else:
                ticket.match.available_tickets += 1

        # Помечаем билет как отмененный
        ticket.status = 'cancelled'

        db.session.commit()

        flash('Билет успешно отменен.', 'success')
        return redirect(url_for('main.my_tickets'))

    except Exception as e:
        db.session.rollback()
        flash(f'Произошла ошибка при отмене билета: {str(e)}', 'error')
        return redirect(url_for('main.ticket_detail', ticket_id=ticket_id))


@bp.route('/ticket/<int:ticket_id>/download')
@login_required_custom
def download_ticket(ticket_id):
    """Скачивание билета в PDF"""
    ticket = Ticket.query.get_or_404(ticket_id)

    if ticket.user_id != current_user.id and not current_user.is_admin():
        flash('У вас нет доступа к этому билету', 'error')
        return redirect(url_for('main.my_tickets'))

    flash('Функция скачивания PDF в разработке', 'info')
    return redirect(url_for('main.ticket_detail', ticket_id=ticket_id))


# ==================== АНАЛИТИКА ====================

@bp.route('/analytics/players')
def players_analytics():
    """Аналитика игроков"""
    players = Player.query.all()
    teams = Team.query.all()
    players_data = []

    for player in players:
        efficiency = VolleyballAnalytics.calculate_player_efficiency(player.id)
        players_data.append({
            'player': player,
            'efficiency': efficiency
        })

    players_data.sort(key=lambda x: x['efficiency']['total_efficiency'], reverse=True)

    # Проверяем есть ли реальные данные
    has_real_data = any(PlayerStats.query.first() is not None for _ in [1])

    return render_template('analytics/players.html',
                           players_data=players_data,
                           teams=teams,
                           has_real_data=has_real_data)


@bp.route('/analytics/player/<int:player_id>')
def player_detailed_analytics(player_id):
    """Детальная аналитика игрока"""
    player = Player.query.get_or_404(player_id)

    # Основная эффективность
    efficiency = VolleyballAnalytics.calculate_player_efficiency(player.id)

    # Данные для графиков
    progress_data = DataVisualizer.get_player_progress_data(player.id)

    # Heat map данные
    heatmap_data = VolleyballAnalytics.generate_heatmap_data(player.id, None)

    return render_template('analytics/player_detail.html',
                           player=player,
                           efficiency=efficiency,
                           progress_data=progress_data,
                           heatmap_data=json.loads(heatmap_data))


@bp.route('/analytics/teams')
def teams_analytics():
    """Сравнение команд"""
    teams = Team.query.all()
    teams_data = []

    for team in teams:
        form = VolleyballAnalytics.get_team_form(team.id)
        teams_data.append({
            'team': team,
            'form': form
        })

    teams_data.sort(key=lambda x: x['form']['win_rate'], reverse=True)

    return render_template('analytics/teams.html', teams_data=teams_data)


@bp.route('/analytics/predictions')
def match_predictions():
    """Прогнозы матчей"""
    upcoming_matches = Match.query.filter(
        Match.status == 'scheduled',
        Match.date >= datetime.now()
    ).order_by(Match.date).all()

    predictions = []
    for match in upcoming_matches:
        prediction = VolleyballAnalytics.predict_match(match.id)
        if prediction:
            predictions.append({
                'match': match,
                'prediction': prediction
            })

    return render_template('analytics/predictions.html', predictions=predictions)


@bp.route('/api/player_progress/<int:player_id>')
def api_player_progress(player_id):
    """API для графика прогресса игрока"""
    progress_data = DataVisualizer.get_player_progress_data(player_id)
    return jsonify(progress_data)


@bp.route('/api/team_comparison/<int:team1_id>/<int:team2_id>')
def api_team_comparison(team1_id, team2_id):
    """API для сравнения команд"""
    comparison_data = DataVisualizer.get_team_comparison_data(team1_id, team2_id)
    return jsonify(comparison_data)

@bp.route('/create_test_data')
def create_test_data():
    """Создание тестовых данных для аналитики"""
    try:
        # Создаем тестовые матчи если их нет
        teams = Team.query.all()
        if len(teams) >= 2:
            test_match = Match(
                home_team_id=teams[0].id,
                away_team_id=teams[1].id,
                date=datetime.now(),
                location='Тестовая арена',
                tournament_round='Тестовый раунд',
                status='completed'
            )
            db.session.add(test_match)
            db.session.flush()

            # Создаем тестовую статистику для игроков
            for player in Player.query.limit(5).all():
                stats = PlayerStats(
                    player_id=player.id,
                    match_id=test_match.id,
                    attacks=15,
                    attack_points=8,
                    blocks=3,
                    aces=2,
                    digs=5,
                    errors=4
                )
                db.session.add(stats)

            db.session.commit()
            flash('Тестовые данные созданы!', 'success')
        else:
            flash('Нужно создать хотя бы 2 команды', 'error')

    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка: {str(e)}', 'error')

    return redirect(url_for('main.players_analytics'))