# История изменений (Changelog)

Все заметные улучшения, новые возможности и исправления ошибок в **Pirate Token Farm**.

---

## Последнее обновление

### Что добавлено
- **Автоматическое нажатие кнопки награды («ПОЛУЧИТЬ» / `CLAIM`):**
  - Добавлены шаблоны `claim_btn.png` (`ПОЛУЧИТЬ`) и `claim_btn_en.png` (`CLAIM`) с поддержкой обычных и 4:3 letterboxed-экранов, контроллерной иконки `(A)` слева от текста (автоматическое центрирование клика по всей кнопке) и многостраничного получения наград (до 4 экранов подряд) в методах 1 и 2.
  - Интеграция с локальным оповещением выпадения наград гарантирует снятие скриншота до нажатия «Получить» / `CLAIM`.
- **Автоматический обход окон ошибок Fortnite («ВОЗНИКЛА ПРОБЛЕМА!» / `FailedToConnect`):**
  - Добавлено двухслойное распознавание окна ошибки: нормализованные шаблоны кнопок «ПРОДОЛЖИТЬ» / `CONTINUE` (`continue_btn` и `continue_btn_en`) и языконезависимый структурный HSV-поиск (красный знак `!`, две синие разделительные полосы и кнопка подтверждения снизу).
  - При появлении ошибки подключения программа нажимает «Продолжить», дожидается закрытия модального окна и автоматически возобновляет цикл фарма в методах 1 и 2 (включая возврат в очередь из лобби даже при выключенном запасном «Играть» и выход из таймера ожидания в методе 2 без зависаний на Esc-меню).
- **Поддержка английской версии Fortnite (EN + RU):**
  - Добавлены шаблоны интерфейса для английского клиента Fortnite (`PLAY`, `PLAY AGAIN`, `RETURN TO LOBBY`, `CONNECTING...`, `ESC DONE`, `Solo`, `Squad` и `Fill`) с автоматическим переключением между русской и английской версиями без изменения настроек.
  - Для английского лобби проверяются оба маркера (`Squad` и `Fill`, с защитой от ложного срабатывания на `No Fill`).
- **Строгая многоступенчатая проверка состояний в окне выбора режима:**
  - Языконезависимое определение выбранного режима «Отряд» по жёлтому индикатору под 4-й иконкой в «Размер команды».
  - Последовательная проверка всех состояний перед любым действием и закрытием окна: выбор 4-й иконки «Отряд» → снятие блокировки «Заполнение команды» (`ЗАПОЛНИТЬ` / `FILL`) → обязательная перепроверка на 2 кадрах подряд → закрытие (`Esc` / `ESC ГОТОВО` / `ESC DONE`) → повторная проверка плашки режима в лобби перед нажатием «Играть».
- **Автопроверка и восстановление режима «Отряд, Заполнить»:**
  - Перед стартом матча в лобби (в методе 2 и при каждом выходе в лобби) программа проверяет плашку режима над кнопкой «Играть».
  - В методе 1 («Играть снова») каждые 10-15 минут после завершения матча бот вместо «Играть снова» выходит в лобби, проверяет режим и возвращает «Отряд, Заполнить», если игра сбросила выбор на «Одиночки».
  - При выборе режима скрипт дожидается разблокировки строки «Заполнение команды» после клика по «Отряд», проверяет состояние «ЗАПОЛНИТЬ» / «FILL» по цвету переключателя (HSV) и тексту подписи, меняет его только если стоит «НЕ ЗАПОЛНЯТЬ» / «NO FILL», и закрывает окно клавишей Esc или кнопкой «Готово» / «DONE» с проверкой закрытия.
- **Поддержка всех разрешений и форматов мониторов (720p, 1080p, 1440p, 4K, 4:3, 16:10, 21:9):**
  - Плотная 28-шаговая сетка масштабирования (`0.50x .. 2.15x`) и автоматическая нормализация нестандартных пропорций.
  - Поиск по внутреннему ядру кнопок (`CORE_BOXES`) и двухполярное распознавание «Играть снова» и «Вернуться в лобби» как в жёлтом, так и в тёмном выделении, с полной изоляцией от 3D-фона.
- **Защита фокуса, курсора и лобби:**
  - Автоматическая остановка автофарма и мгновенное отпускание всех клавиш при сворачивании или потере фокуса окна Fortnite.
  - Перевод курсора в центр экрана и строго горизонтальное движение камеры (`dy = 0`) в Анти-АФК, чтобы мышь не задевала карту сверху или панель уведомлений снизу.
  - Задержка на удары киркой после клика «Играть» и в главном меню, чтобы исключить случайное нажатие «Отмена».

### Что исправлено
- Исправлено распознавание английского переключателя `NO FILL` на цветном скрине и отсечение серых/обесцвеченных состояний `Play` / `Cancel` в лобби.
- Исправлено зажатие ЛКМ при выключенной настройке «Удары киркой» и заблокированы клики/подсветка по неактивным чипам, неактивной кнопке «Остановить» и смене режима во время работы.
- Усилена проверка окна Fortnite: `active_fortnite_hwnd` проверяет класс окна `UnrealWindow`, отсекает окна браузера/проводника/Краш-репортера с заголовком Fortnite и фильтрует кратковременные пустые кадры смены фокуса.
- Исправлена работа в оконном режиме Fortnite: `monitor_rect_for_hwnd` захватывает и кликает по клиентской области окна (`GetClientRect` + `ClientToScreen`), а также исправлено сохранение настроек в `%APPDATA%\PirateTokenFarm\settings.json` при отсутствии прав записи рядом с `.exe`.
- Исправлены сценарии восстановления после сбоев: метод 1 корректно восстанавливает цикл при выключенном запасном «Играть», метод 2 выходит в лобби по 45-секундному таймауту `Play` и напрямую нажимает «Вернуться в лобби» после окончания матча, а метод 3 лениво инициализирует OpenCV и дожидается первого фокуса Fortnite.
- Исправлены аппаратные скан-коды горячих клавиш (включая `a..z`, OEM-пунктуацию и Numpad), добавлена защита от сочетаний с `Ctrl`/`Shift`/`Alt`/`Win` и от ложного срабатывания при переназначении или пересечении с клавишами навигации, добавлены компактные подписи кнопок (`PGDN`, `NUM*` и др.).
- Улучшена вёрстка при высоком DPI Windows (учёт панели задач `rcWork`, корректный порядок `scrollregion`, 1D-кеш градиента фона) и исправлен само-хеш `SHA256SUMS.txt` в GitHub Actions релизе.
- Усилена защита от случайного двойного клика по «Играть» / «Play» и отмены поиска матча: увеличен кулдаун нажатия `play_button` с 6.0 до 10.0 секунд (больше цикла ожидания 7.5 с) и добавлена проверка жёлтого фона кнопки, отсеивающая фиолетовые и серые состояния «Отмена» / `Cancel`.
- Исправлен сбой якорной привязки кнопки «ESC ГОТОВО» (`0.96x` вместо `1.00x`), из-за которого области проверки текста смещались вниз на 24px, цикл преждевременно выходил при заблокированном «Заполнении команды» и выключал уже активное «ЗАПОЛНИТЬ» в «НЕ ЗАПОЛНЯТЬ».
- Исправлена ошибка, из-за которой в окне выбора режима переключатель «Заполнить» нажимался до окончания серверного обновления «Одиночки -> Отряд» (когда строка была «ЗАБЛОКИРОВАНО»), что приводило к переключению на «НЕ ЗАПОЛНЯТЬ».
- Исправлено закрытие модального окна настройки режима: добавлено плавное пробуждение Slate-наведения курсора, нажатие клавиши Esc и резервный клик по «ESC ГОТОВО» / «ESC DONE» с проверкой исчезновения окна.
- Исправлено распознавание вырезанной области режима на 4K-мониторах (`is_roi=True`, `expected_scale`).
- Исправлено застревание метода 1 на послематчевом экране, если присутствует только кнопка «Вернуться в лобби» без «Играть снова».
- Исправлен пропуск клика «Играть снова» на другом ПК за счёт пробуждения Slate-наведения (`MOUSEEVENTF_MOVE`), увеличенных задержек клика, подтверждающего повторного клика и `SetProcessDpiAwarenessContext` (Per-Monitor V2) для Windows DPI 125%-175%.

---

## English Summary

### Added
- **Automatic Fortnite reward screen dismissal (`CLAIM` / `ПОЛУЧИТЬ`):** Added `claim_btn.png` and `claim_btn_en.png` with letterbox support, gamepad `(A)` pill centering, multi-page reward claiming (up to 4 screens), and pre-click screenshot coordination across Method 1 and Method 2.
- **Automatic Fortnite error popup recovery (`THERE WAS A PROBLEM!` / `FailedToConnect`):**
  - Added dual-layer error dismissal combining illumination-normalized `ПРОДОЛЖИТЬ` / `CONTINUE` templates with a language-independent structural detector (red `!` badge, dual electric-blue dividers, and centered confirm button).
  - Automatically clicks Continue, waits for the dialog to close, and resumes the farming loop in both Method 1 (re-queueing from lobby safely) and Method 2 (breaking out of the match wait timer without stalling on the Esc menu).
- **English Fortnite client support (EN + RU):** Added English UI templates (`PLAY`, `PLAY AGAIN`, `RETURN TO LOBBY`, `CONNECTING...`, `ESC DONE`, `Solo`, `Squad`, `Fill`) with automatic Russian/English detection and explicit `No Fill` rejection.
- **Strict multi-state modal verification:** Verifies the 4th Squads icon yellow indicator, unlocked Team Fill state, and Fill ON state across 2 consecutive frames before closing, then re-verifies the lobby mode pill before clicking Play.
- **Automatic Squads & Team Fill recovery:** Checks the lobby mode pill above Play before queueing in Method 2 and every 10-15 minutes via lobby return in Method 1; switches from Solo to Squads (4 players) and ensures Fill is ON without accidentally toggling it OFF while unlocking.
- **Multi-resolution & Ultrawide matching (`720p .. 4K`, `4:3`, `16:10`, `21:9`):** 28-step scale pyramid (`0.50x .. 2.15x`), inner-core button matching isolated from 3D backgrounds, dual-polarity matching for Play Again / Return to Lobby, and ROI scale hints for 4K.
- **Focus & cursor safety:** Auto-stops autofarm immediately when Fortnite is minimized or loses focus, keeps Anti-AFK camera movement strictly horizontal (`dy = 0`) around screen center, and prevents accidental double-clicks on Play/Cancel.

### Fixed
- Fixed English `NO FILL` gray toggle detection on real color frames and rejected desaturated/gray `Play`/`Cancel` states.
- Fixed LMB hold activating when pickaxe swings were disabled, and blocked clicks/hover on scrimmed chips and inactive buttons.
- Validated `UnrealWindow` window class in foreground detection, filtered transient focus-switch `NULL` handles, and added windowed-mode client-rect coordinate capture (`GetClientRect` + `ClientToScreen`).
- Fixed state-machine recovery across Method 1 (`safe=False` after return to lobby), Method 2 (`Play` 45s timeout and direct post-match `Return to Lobby`), and Method 3 (lazy `Matcher` and initial focus wait).
- Expanded layout-independent hardware scan codes in `KB_HOTKEY_MAP`, added modifier-chord and Numpad/Nav cluster disambiguation, rebind debounce, and compact UI key labels (`PGDN`, `NUM*`).
- Fixed High-DPI `rcWork` taskbar sizing, `scrollregion` ordering, 1D gradient caching, `%APPDATA%` config fallback, Win32 `use_last_error=True`, and `SHA256SUMS.txt` self-hashing in GitHub Actions.
- Hardened Play/Cancel protection: raised `play_button` cooldown from 6.0s to 10.0s (exceeding Method 1's 7.5s loop delay) and added yellow-HSV verification so non-yellow `Cancel`/loading states cannot be clicked.
- Fixed `esc_gotovo` scale tie-break (`0.96x` preempting `1.00x`) and centered modal offsets so async Fill locks no longer trigger early exit or accidental Fill OFF toggles.
- Fixed modal Fill toggle accidentally flipping `ЗАПОЛНИТЬ` to `НЕ ЗАПОЛНЯТЬ` when Fortnite delayed unlocking Team Fill after clicking Squads.
- Fixed modal dismissal reliability by waiting for async party updates to settle, closing via `Esc` with `ESC ГОТОВО` / `ESC DONE` fallback click, and verifying modal exit.
- Fixed Slate UI hover registration and Windows Per-Monitor DPI V2 coordinate alignment across different PCs and monitor scales.
