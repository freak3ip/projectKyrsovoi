class FormHandler {
    constructor() {
        this.initFormHandlers();
    }

    initFormHandlers() {
        this.handleTeamSelection();
        this.handleMatchForm();
        this.handlePlayerForm();
        this.handleStatsForm();
    }

    handleTeamSelection() {
        //Валидация выбора разных команд в матче
        const homeTeamSelect = document.getElementById('home_team_id');
        const awayTeamSelect = document.getElementById('away_team_id');

        if (homeTeamSelect && awayTeamSelect) {
            const validateTeams = () => {
                if (homeTeamSelect.value && awayTeamSelect.value && homeTeamSelect.value === awayTeamSelect.value) {
                    this.showFieldError(awayTeamSelect, 'Команды не могут быть одинаковыми!');
                    awayTeamSelect.value = '';
                } else {
                    this.clearFieldError(awayTeamSelect);
                }
            };

            homeTeamSelect.addEventListener('change', validateTeams);
            awayTeamSelect.addEventListener('change', validateTeams);
        }
    }

    handleMatchForm() {
        //Автозаполнение даты матча
        const dateInput = document.getElementById('date');
        if (dateInput && !dateInput.value) {
            const now = new Date();
            now.setHours(now.getHours() + 1);
            dateInput.value = now.toISOString().slice(0, 16);
        }
    }

    handlePlayerForm() {
        //Валидация игрового номера
        const numberInput = document.getElementById('number');
        if (numberInput) {
            numberInput.addEventListener('change', (e) => {
                const value = parseInt(e.target.value);
                if (value < 1 || value > 99) {
                    this.showFieldError(numberInput, 'Игровой номер должен быть от 1 до 99');
                    e.target.value = '';
                } else {
                    this.clearFieldError(numberInput);
                }
            });
        }

        //Валидация роста
        const heightInput = document.getElementById('height');
        if (heightInput) {
            heightInput.addEventListener('change', (e) => {
                const value = parseInt(e.target.value);
                if (value && (value < 150 || value > 220)) {
                    this.showFieldError(heightInput, 'Рост должен быть от 150 до 220 см');
                    e.target.value = '';
                } else {
                    this.clearFieldError(heightInput);
                }
            });
        }
    }

    handleStatsForm() {
        //Валидация статистики игроков
        const statInputs = document.querySelectorAll('input[class*="stat-input"]');
        statInputs.forEach(input => {
            input.addEventListener('change', (e) => {
                const value = parseInt(e.target.value) || 0;
                if (value < 0) {
                    this.showFieldError(input, 'Значение не может быть отрицательным');
                    e.target.value = 0;
                } else {
                    this.clearFieldError(input);
                }
            });
        });

        //Авторасчет эффективности
        this.initEfficiencyCalculator();
    }

    initEfficiencyCalculator() {
        const calculateEfficiency = (playerId) => {
            const attacks = parseInt(document.getElementById(`player_${playerId}_attacks`).value) || 0;
            const attackPoints = parseInt(document.getElementById(`player_${playerId}_attack_points`).value) || 0;
            const blocks = parseInt(document.getElementById(`player_${playerId}_blocks`).value) || 0;
            const aces = parseInt(document.getElementById(`player_${playerId}_aces`).value) || 0;
            const digs = parseInt(document.getElementById(`player_${playerId}_digs`).value) || 0;
            const errors = parseInt(document.getElementById(`player_${playerId}_errors`).value) || 0;

            const totalActions = attacks + blocks + aces + digs;
            if (totalActions === 0) return 0;

            const successfulActions = attackPoints + blocks + aces + digs;
            return ((successfulActions - errors) / totalActions * 100).toFixed(1);
        };

        //Обновляем эффективность при изменении статистики
        document.querySelectorAll('.stat-input').forEach(input => {
            input.addEventListener('input', (e) => {
                const playerId = e.target.name.split('_')[1];
                const efficiency = calculateEfficiency(playerId);
                const efficiencyElement = document.getElementById(`efficiency_${playerId}`);
                if (efficiencyElement) {
                    efficiencyElement.textContent = `${efficiency}%`;

                    //Цвет в зависимости от эффективности
                    const effValue = parseFloat(efficiency);
                    if (effValue > 60) {
                        efficiencyElement.className = 'badge bg-success';
                    } else if (effValue > 40) {
                        efficiencyElement.className = 'badge bg-warning';
                    } else {
                        efficiencyElement.className = 'badge bg-danger';
                    }
                }
            });
        });
    }

    showFieldError(field, message) {
        field.classList.add('is-invalid');

        let errorDiv = field.parentNode.querySelector('.field-error');
        if (!errorDiv) {
            errorDiv = document.createElement('div');
            errorDiv.className = 'field-error invalid-feedback';
            field.parentNode.appendChild(errorDiv);
        }

        errorDiv.textContent = message;
    }

    clearFieldError(field) {
        field.classList.remove('is-invalid');
        const errorDiv = field.parentNode.querySelector('.field-error');
        if (errorDiv) {
            errorDiv.remove();
        }
    }

    //AJAX загрузка данных
    async loadTeams() {
        try {
            const response = await fetch('/api/teams');
            return await response.json();
        } catch (error) {
            console.error('Error loading teams:', error);
            return [];
        }
    }
}

//Инициализация обработчиков форм
document.addEventListener('DOMContentLoaded', function() {
    window.formHandler = new FormHandler();
});