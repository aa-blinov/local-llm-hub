const messages = {
  en: {
    skip: "Skip to content",
    navHow: "How it works",
    navEngines: "Engines",
    navPrivacy: "Privacy",
    eyebrow: "Local AI for Apple Silicon",
    heroTitle: "A local assistant in four deliberate steps.",
    heroLede: "Run a language model on your own Mac. The panel handles setup, downloads and memory checks, then gets out of the way.",
    step1Title: "Install an engine",
    step1Text: "Choose MLX, llama.cpp, mlx-lm, Rapid-MLX or oMLX. The panel installs it and keeps the log readable.",
    step2Title: "Download a model",
    step2Text: "Fetch from Hugging Face with progress, resume after an interruption, or point the panel at models already on disk.",
    step3Title: "Start the assistant",
    step3Text: "Weights, KV cache and prefix cache are estimated before launch. If the Mac is short on memory, the panel says so first.",
    step4Title: "Ask a question",
    step4Text: "Type in the panel and send. The answer is generated on this Mac; conversation text is not stored.",
    installLabel: "Quick start",
    installTitle: "Install on your Mac.",
    installText: "One command creates the environment, installs MLX and opens the panel.",
    copy: "Copy",
    copied: "Copied",
    download: "Download release",
    guide: "Installation guide",
    reqSystem: "System",
    reqDisk: "Free disk",
    reqDiskValue: "About 20 GB",
    reqTools: "Tools",
    reqLicense: "License",
    ready: "Ready to start",
    simpleAlt: "Local LLM Hub Simple view",
    proofCaption: "The Simple view keeps the next action visible and the finished steps folded away.",
    enginesEyebrow: "One model, several engines",
    enginesTitle: "Pick the engine that fits the model.",
    enginesText: "MLX folders can run on MLX, mlx-lm, Rapid-MLX and oMLX. GGUF files run on llama.cpp with Metal. The model is downloaded once.",
    engineMlx: "mlx-vlm with prefix cache, KV compression and long contexts.",
    engineLlama: "GGUF and multimodal models served locally with Metal.",
    engineMlxLm: "Apple's compact server for supported MLX language models.",
    engineRapid: "OpenAI- and Anthropic-compatible serving for coding agents.",
    engineOmlx: "Continuous batching and tiered SSD caching. Requires macOS 15+.",
    new: "New",
    componentsAlt: "Local LLM Hub Programs and models view",
    privacyEyebrow: "Local by default",
    privacyTitle: "Your Mac keeps the conversation.",
    privacy1Title: "No cloud inference",
    privacy1Text: "The panel talks to engines on 127.0.0.1. Prompts and answers do not leave the Mac.",
    privacy2Title: "No telemetry",
    privacy2Text: "The application does not send usage data. Network access is for package installation and model downloads.",
    privacy3Title: "No saved answers",
    privacy3Text: "The event log records starts, stops and token counts, not conversation text.",
    finalEyebrow: "Open source, readable in full",
    finalTitle: "Start with one command.",
    finalText: "The panel, the Electron window and the installation scripts are all in the repository.",
    viewSource: "View source",
    footerNote: "macOS · Apple Silicon · Everything stays on this Mac",
    language: "Switch language",
  },
  ru: {
    skip: "К содержимому",
    navHow: "Как это работает",
    navEngines: "Движки",
    navPrivacy: "Приватность",
    eyebrow: "Локальный ИИ для Apple Silicon",
    heroTitle: "Локальный помощник в четыре понятных шага.",
    heroLede: "Запускайте языковую модель на своём Mac. Панель берёт на себя установку, загрузку и проверку памяти, а затем не мешает работе.",
    step1Title: "Установите движок",
    step1Text: "Выберите MLX, llama.cpp, mlx-lm, Rapid-MLX или oMLX. Панель установит его и покажет понятный журнал.",
    step2Title: "Скачайте модель",
    step2Text: "Загружайте с Hugging Face с прогрессом и продолжением после обрыва или укажите модели, которые уже есть на диске.",
    step3Title: "Запустите помощника",
    step3Text: "Перед запуском панель оценивает веса, KV-кэш и prefix cache. Если памяти мало, она предупредит заранее.",
    step4Title: "Задайте вопрос",
    step4Text: "Введите вопрос в панели и отправьте. Ответ создаётся на этом Mac; текст разговора не сохраняется.",
    installLabel: "Быстрый старт",
    installTitle: "Установите на Mac.",
    installText: "Одна команда создаст окружение, установит MLX и откроет панель.",
    copy: "Копировать",
    copied: "Скопировано",
    download: "Скачать релиз",
    guide: "Инструкция по установке",
    reqSystem: "Система",
    reqDisk: "Свободно",
    reqDiskValue: "Около 20 ГБ",
    reqTools: "Инструменты",
    reqLicense: "Лицензия",
    ready: "Готов к запуску",
    simpleAlt: "Простой экран Local LLM Hub",
    proofCaption: "Простой экран оставляет следующее действие на виду, а завершённые шаги сворачивает.",
    enginesEyebrow: "Одна модель, несколько движков",
    enginesTitle: "Выберите движок под модель.",
    enginesText: "Папки MLX работают на MLX, mlx-lm, Rapid-MLX и oMLX. GGUF запускается через llama.cpp с Metal. Модель скачивается один раз.",
    engineMlx: "mlx-vlm с prefix cache, сжатием KV-кэша и длинным контекстом.",
    engineLlama: "GGUF и мультимодальные модели локально с Metal.",
    engineMlxLm: "Компактный сервер Apple для поддерживаемых языковых моделей MLX.",
    engineRapid: "Совместим с OpenAI и Anthropic, удобен для coding-агентов.",
    engineOmlx: "Непрерывный батчинг и многоуровневый SSD-кэш. Нужен macOS 15+.",
    new: "Новое",
    componentsAlt: "Экран программ и моделей Local LLM Hub",
    privacyEyebrow: "Локально по умолчанию",
    privacyTitle: "Разговор остаётся на вашем Mac.",
    privacy1Title: "Без облачного inference",
    privacy1Text: "Панель общается с движками на 127.0.0.1. Запросы и ответы не покидают Mac.",
    privacy2Title: "Без телеметрии",
    privacy2Text: "Приложение не отправляет данные об использовании. Сеть нужна только для установки пакетов и загрузки моделей.",
    privacy3Title: "Без сохранения ответов",
    privacy3Text: "Журнал записывает запуски, остановки и количество токенов, но не текст разговора.",
    finalEyebrow: "Открытый код, который можно прочитать",
    finalTitle: "Начните с одной команды.",
    finalText: "Панель, окно Electron и скрипты установки находятся в репозитории.",
    viewSource: "Исходный код",
    footerNote: "macOS · Apple Silicon · Всё остаётся на этом Mac",
    language: "Переключить язык",
  },
};

const toggle = document.querySelector(".lang-toggle");
const copyButton = document.querySelector("[data-copy='command']");
let language = localStorage.getItem("llm-hub-landing-lang")
  || (navigator.language.toLowerCase().startsWith("ru") ? "ru" : "en");

function applyLanguage(next) {
  language = messages[next] ? next : "en";
  const dict = messages[language];
  document.documentElement.lang = language;
  document.title = language === "ru"
    ? "Local LLM Hub — ваш Mac, ваша модель"
    : "Local LLM Hub — your Mac, your model";
  document.querySelectorAll("[data-i18n]").forEach((node) => {
    const key = node.dataset.i18n;
    if (dict[key]) node.textContent = dict[key];
  });
  document.querySelectorAll("[data-i18n-alt]").forEach((node) => {
    const key = node.dataset.i18nAlt;
    if (dict[key]) node.alt = dict[key];
  });
  toggle.textContent = language === "ru" ? "EN" : "RU";
  toggle.setAttribute("aria-label", dict.language);
  if (copyButton) copyButton.textContent = dict.copy;
  localStorage.setItem("llm-hub-landing-lang", language);
}

toggle.addEventListener("click", () => applyLanguage(language === "ru" ? "en" : "ru"));

copyButton.addEventListener("click", async () => {
  const command = document.querySelector(".command code").textContent.trim();
  try {
    await navigator.clipboard.writeText(command);
    copyButton.textContent = messages[language].copied;
    setTimeout(() => { copyButton.textContent = messages[language].copy; }, 1600);
  } catch {
    copyButton.textContent = messages[language].copy;
  }
});

applyLanguage(language);
