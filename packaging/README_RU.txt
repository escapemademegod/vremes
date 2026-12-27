ARX FATALIS UNIFIED RT — Windows

СОСТАВ
- Windows x64-сборка ArxLibertatis с OpenGL RT/освещением и интегрированной физикой.
- Все импортируемые runtime DLL находятся рядом с app/arx.exe.
- app/data содержит шрифты, локализацию и профиль HRTF OpenAL.
- Лицензии сторонних компонентов находятся в app/licenses.

УСТАНОВКА
1. Нужна оригинальная Arx Fatalis (Steam, GOG или другая версия с data.pak и data2.pak).
2. Распакуйте архив целиком в любую папку.
3. Запустите Install.bat. Если игра не найдена автоматически, укажите папку, в которой лежат data.pak и data2.pak.
4. Установщик копирует приложение в %LOCALAPPDATA%\ArxUnifiedRT и создаёт ярлык на рабочем столе.
5. Запускайте «Arx Fatalis Unified RT».

Установщик не меняет файлы оригинальной игры. Если найдены старые сейвы или cfg.ini в Saved Games\Arx Libertatis, перед копированием создаётся резервная копия.

ГРАФИКА И ФИЗИКА
- Рендерер этой сборки — OpenGL; D3D11 RT и сетевой coop в неё не входят.
- В меню Options доступны RT-пресеты Off / Low / Medium / High / Ultra, Mood, объёмная дымка и параметры отражений/освещения.
- Интегрированы Jolt, cloth и ragdoll. Сохранение обломков между загрузками и визуальная проверка всех RT-режимов ещё требуют проверки в игре.
- DLSS не включён в этот Windows-билд.

УДАЛЕНИЕ
Удалите папку %LOCALAPPDATA%\ArxUnifiedRT и ярлык «Arx Fatalis Unified RT». Папка оригинальной игры не изменяется.

ЖУРНАЛ ОШИБОК
При сбое приложите arx.log из Saved Games\Arx Libertatis.
