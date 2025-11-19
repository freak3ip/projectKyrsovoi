class VolleyballLeague {
    constructor() {
        this.init();
    }

    init() {
        this.initEventListeners();
        this.initAnimations();
        this.initForms();
        console.log('Volleyball League initialized');
    }

    initEventListeners() {
        //Автоматическое скрытие алертов через 5 секунд
        const alerts = document.querySelectorAll('.alert');
        alerts.forEach(alert => {
            setTimeout(() => {
                if (alert && alert.style) {
                    alert.style.opacity = '0';
                    setTimeout(() => alert.remove(), 300);
                }
            }, 5000);
        });

        // Подтверждение удаления с кастомными сообщениями
        document.querySelectorAll('form[onsubmit]').forEach(form => {
            form.addEventListener('submit', function(e) {
                if (!confirm(this.getAttribute('onsubmit').replace('return confirm(', '').replace(')', ''))) {
                    e.preventDefault();
                }
            });
        });

        // Альтернативный способ подтверждения
        document.addEventListener('click', function(e) {
            if (e.target.classList.contains('btn-danger') && e.target.closest('form')) {
                const form = e.target.closest('form');
                const message = form.getAttribute('data-confirm') || 'Вы уверены, что хотите удалить этот элемент?';

                if (!confirm(message)) {
                    e.preventDefault();
                }
            }
        });

        //Плавная прокрутка для якорей
        document.querySelectorAll('a[href^="#"]').forEach(anchor => {
            anchor.addEventListener('click', function (e) {
                e.preventDefault();
                const target = document.querySelector(this.getAttribute('href'));
                if (target) {
                    target.scrollIntoView({
                        behavior: 'smooth',
                        block: 'start'
                    });
                }
            });
        });

        //Подтверждение удаления
        document.querySelectorAll('[data-confirm]').forEach(element => {
            element.addEventListener('click', (e) => {
                const message = element.getAttribute('data-confirm') || 'Вы уверены?';
                if (!confirm(message)) {
                    e.preventDefault();
                }
            });
        });
    }

    initAnimations() {
        //Анимация появления элементов при загрузке
        const observerOptions = {
            threshold: 0.1,
            rootMargin: '0px 0px -50px 0px'
        };

        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('fade-in');
                    observer.unobserve(entry.target);
                }
            });
        }, observerOptions);

        //Наблюдаем за карточками и таблицами
        document.querySelectorAll('.card, .table-responsive').forEach(el => {
            observer.observe(el);
        });
    }

    initForms() {
        //Валидация форм
        const forms = document.querySelectorAll('form[novalidate]');
        forms.forEach(form => {
            form.addEventListener('submit', (e) => {
                if (!this.validateForm(form)) {
                    e.preventDefault();
                    this.showFormErrors(form);
                }
            });
        });
    }

    validateForm(form) {
        let isValid = true;
        const inputs = form.querySelectorAll('input[required], select[required], textarea[required]');

        inputs.forEach(input => {
            if (!input.value.trim()) {
                isValid = false;
                this.markInvalid(input, 'Это поле обязательно для заполнения');
            } else {
                this.markValid(input);
            }
        });

        return isValid;
    }

    markInvalid(input, message) {
        input.classList.add('is-invalid');
        input.classList.remove('is-valid');

        //Удаляем старые сообщения об ошибках
        const existingError = input.parentNode.querySelector('.invalid-feedback');
        if (existingError) {
            existingError.remove();
        }

        //Добавляем новое сообщение
        const errorDiv = document.createElement('div');
        errorDiv.className = 'invalid-feedback';
        errorDiv.textContent = message;
        input.parentNode.appendChild(errorDiv);
    }

    markValid(input) {
        input.classList.remove('is-invalid');
        input.classList.add('is-valid');

        const existingError = input.parentNode.querySelector('.invalid-feedback');
        if (existingError) {
            existingError.remove();
        }
    }

    showFormErrors(form) {
        const firstInvalid = form.querySelector('.is-invalid');
        if (firstInvalid) {
            firstInvalid.focus();
        }
    }

    //Утилиты для работы с API
    async apiCall(url, options = {}) {
        try {
            const response = await fetch(url, {
                headers: {
                    'Content-Type': 'application/json',
                    ...options.headers
                },
                ...options
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            return await response.json();
        } catch (error) {
            console.error('API call failed:', error);
            throw error;
        }
    }

    //Показ уведомлений
    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `alert alert-${type} alert-dismissible fade show`;
        notification.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;

        document.querySelector('.container').prepend(notification);

        setTimeout(() => {
            if (notification.parentNode) {
                notification.remove();
            }
        }, 5000);
    }

    //Загрузка данных
    showLoading(element) {
        element.innerHTML = '<div class="loading"></div>';
        element.disabled = true;
    }

    hideLoading(element, originalText) {
        element.innerHTML = originalText;
        element.disabled = false;
    }
}

//Инициализация при загрузке страницы
document.addEventListener('DOMContentLoaded', function() {
    window.volleyballApp = new VolleyballLeague();
});