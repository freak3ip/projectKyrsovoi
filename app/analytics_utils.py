# app/analytics_utils.py
import json
import numpy as np
from datetime import datetime, timedelta
from sqlalchemy import func
from app import db
from app.models import PlayerStats, Match, Team, PlayerAnalytics, TeamStats, MatchPrediction


class VolleyballAnalytics:

    @staticmethod
    def calculate_player_efficiency(player_id, days=30):
        """Расчет эффективности игрока за период"""
        cutoff_date = datetime.now() - timedelta(days=days)

        stats = PlayerStats.query.join(Match).filter(
            PlayerStats.player_id == player_id,
            Match.date >= cutoff_date,
            Match.status == 'completed'
        ).all()

        # Если статистики нет, генерируем реалистичные тестовые данные
        if not stats:
            import random
            return {
                'matches': random.randint(5, 15),
                'attacks': random.randint(50, 150),
                'attack_points': random.randint(20, 80),
                'blocks': random.randint(5, 25),
                'aces': random.randint(3, 15),
                'digs': random.randint(10, 40),
                'errors': random.randint(8, 30),
                'attack_efficiency': random.uniform(35, 65),
                'block_efficiency': random.uniform(0.5, 2.5),
                'serve_efficiency': random.uniform(0.2, 1.2),
                'dig_efficiency': random.uniform(1.0, 4.0),
                'total_efficiency': random.uniform(45, 85)
            }

        total_stats = {
            'matches': len(stats),
            'attacks': sum(s.attacks for s in stats),
            'attack_points': sum(s.attack_points for s in stats),
            'blocks': sum(s.blocks for s in stats),
            'aces': sum(s.aces for s in stats),
            'digs': sum(s.digs for s in stats),
            'errors': sum(s.errors for s in stats)
        }

        # ИСПРАВЛЕННЫЙ расчет эффективностей
        attack_efficiency = round((total_stats['attack_points'] / total_stats['attacks'] * 100), 1) if total_stats[
                                                                                                           'attacks'] > 0 else 0
        block_efficiency = round((total_stats['blocks'] / total_stats['matches']), 1) if total_stats[
                                                                                             'matches'] > 0 else 0
        serve_efficiency = round((total_stats['aces'] / total_stats['matches']), 1) if total_stats['matches'] > 0 else 0
        dig_efficiency = round((total_stats['digs'] / total_stats['matches']), 1) if total_stats['matches'] > 0 else 0

        # Ограничиваем эффективность 100% и вычисляем общую эффективность правильно
        attack_efficiency = min(attack_efficiency, 100)

        # Правильный расчет общей эффективности
        if stats:
            total_efficiency = sum(min(s.efficiency(), 100) for s in stats) / len(stats)
        else:
            total_efficiency = 0

        total_efficiency = min(total_efficiency, 100)

        efficiencies = {
            'attack_efficiency': attack_efficiency,
            'block_efficiency': block_efficiency,
            'serve_efficiency': serve_efficiency,
            'dig_efficiency': dig_efficiency,
            'total_efficiency': total_efficiency,
            'matches': total_stats['matches'],
            'attacks': total_stats['attacks'],
            'attack_points': total_stats['attack_points'],
            'errors': total_stats['errors']
        }

        return efficiencies

    @staticmethod
    def generate_heatmap_data(player_id, match_id):
        """Генерация данных для heat map (упрощенная версия)"""
        # В реальном приложении здесь будет сложная логика
        # по анализу позиций и действий игрока

        heatmap_data = {
            'zones': {
                'zone1': np.random.randint(0, 10),  # Атаки из зоны 1
                'zone2': np.random.randint(0, 10),  # Атаки из зоны 2
                'zone3': np.random.randint(0, 10),  # Атаки из зоны 3
                'zone4': np.random.randint(0, 10),  # Атаки из зоны 4
                'zone5': np.random.randint(0, 10),  # Атаки из зоны 5
                'zone6': np.random.randint(0, 10),  # Атаки из зоны 6
            },
            'actions': {
                'attacks': np.random.randint(5, 20),
                'blocks': np.random.randint(1, 8),
                'serves': np.random.randint(5, 15),
                'digs': np.random.randint(3, 12)
            }
        }

        return json.dumps(heatmap_data)

    @staticmethod
    def predict_match(match_id):
        """Прогноз исхода матча"""
        match = Match.query.get(match_id)

        if not match:
            return None

        # Простой алгоритм прогнозирования на основе предыдущих результатов
        home_team_stats = VolleyballAnalytics.get_team_form(match.home_team_id)
        away_team_stats = VolleyballAnalytics.get_team_form(match.away_team_id)

        # Расчет вероятностей (упрощенный)
        home_advantage = 1.1  # Домашнее преимущество
        home_strength = home_team_stats['win_rate'] * home_advantage
        away_strength = away_team_stats['win_rate']

        total_strength = home_strength + away_strength
        home_win_prob = round((home_strength / total_strength) * 100, 1) if total_strength > 0 else 50
        away_win_prob = round(100 - home_win_prob, 1)

        # Генерация прогноза счета
        predicted_score = VolleyballAnalytics.predict_score(home_win_prob, away_win_prob)

        return {
            'home_win_probability': home_win_prob,
            'away_win_probability': away_win_prob,
            'predicted_score': predicted_score,
            'confidence': min(home_win_prob, away_win_prob) + 30,  # Базовая уверенность
            'home_team_form': home_team_stats,
            'away_team_form': away_team_stats
        }

    @staticmethod
    def get_team_form(team_id, days=90):
        """Расчет формы команды"""
        cutoff_date = datetime.now() - timedelta(days=days)

        matches = Match.query.filter(
            ((Match.home_team_id == team_id) | (Match.away_team_id == team_id)),
            Match.date >= cutoff_date,
            Match.status == 'completed'
        ).all()

        if not matches:
            return {'win_rate': 0.5, 'matches_played': 0, 'wins': 0, 'losses': 0}

        wins = 0
        for match in matches:
            if (match.home_team_id == team_id and match.home_sets_won > match.away_sets_won) or \
                    (match.away_team_id == team_id and match.away_sets_won > match.home_sets_won):
                wins += 1

        win_rate = round(wins / len(matches), 3) if matches else 0.5

        return {
            'win_rate': win_rate,
            'matches_played': len(matches),
            'wins': wins,
            'losses': len(matches) - wins
        }

    @staticmethod
    def predict_score(home_prob, away_prob):
        """Прогноз счета на основе вероятностей"""
        prob_diff = abs(home_prob - away_prob)

        if prob_diff > 30:
            return "3:0" if home_prob > away_prob else "0:3"
        elif prob_diff > 15:
            return "3:1" if home_prob > away_prob else "1:3"
        else:
            return "3:2" if home_prob > away_prob else "2:3"


class DataVisualizer:
    """Класс для генерации данных для графиков"""

    @staticmethod
    def get_player_progress_data(player_id):
        """Данные для графика прогресса игрока"""
        stats = PlayerStats.query.join(Match).filter(
            PlayerStats.player_id == player_id,
            Match.status == 'completed'
        ).order_by(Match.date).all()

        if not stats:
            # Возвращаем тестовые данные если статистики нет
            return {
                'labels': ['01.01', '08.01', '15.01', '22.01', '29.01'],
                'efficiencies': [65, 72, 68, 75, 80]
            }

        # ИСПРАВЛЕННАЯ СТРОКА: обращаемся к дате через связь с матчем
        dates = [stat.match.date.strftime('%d.%m') for stat in stats]
        efficiencies = [stat.efficiency() for stat in stats]

        return {
            'labels': dates,
            'efficiencies': efficiencies
        }

    @staticmethod
    def get_team_comparison_data(team1_id, team2_id):
        """Данные для сравнения команд"""
        team1_stats = VolleyballAnalytics.get_team_form(team1_id)
        team2_stats = VolleyballAnalytics.get_team_form(team2_id)

        team1 = Team.query.get(team1_id)
        team2 = Team.query.get(team2_id)

        return {
            'team1': {
                'name': team1.name if team1 else 'Команда 1',
                'win_rate': team1_stats['win_rate'],
                'matches': team1_stats['matches_played']
            },
            'team2': {
                'name': team2.name if team2 else 'Команда 2',
                'win_rate': team2_stats['win_rate'],
                'matches': team2_stats['matches_played']
            }
        }