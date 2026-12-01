/**
 * Locale persistence and a tiny reactive signal.
 *
 * Components read copy through `t()`; because `t` reads `localeSignal` inside
 * render, switching the locale re-renders every template that calls it.
 */
import { ref } from 'vue'

export type LocaleCode = 'zh-CN' | 'zh-TW' | 'en' | 'ja' | 'ru' | 'vi'

export interface LocaleOption {
  code: LocaleCode
  /** Endonym: the language's own short name, shown in the switcher. */
  name: string
}

export const locales: readonly LocaleOption[] = [
  { code: 'zh-CN', name: '简体中文' },
  { code: 'zh-TW', name: '繁體中文' },
  { code: 'en', name: 'English' },
  { code: 'ja', name: '日本語' },
  { code: 'ru', name: 'Русский' },
  { code: 'vi', name: 'Tiếng Việt' },
]

const DEFAULT_LOCALE: LocaleCode = 'zh-CN'
const STORAGE_KEY = 'techradar:locale'

type Dictionary = Record<string, string>

const messages: Record<LocaleCode, Dictionary> = {
  'zh-CN': {
    'nav.home': '首页',
    'nav.daily': '每日情报',
    'nav.rankings': '排行榜',
    'nav.topics': '主题榜',
    'nav.projects': 'GitHub 项目',
    'nav.agents': 'AI Agent',
    'nav.models': '大模型',
    'nav.devTest': '开发与测试',
    'nav.productDesign': '产品设计',
    'nav.compare': '项目对比',
    'nav.methodology': '算法与口径',
    'nav.submit': '提交项目',

    'lang.label': '语言',
    'lang.menu': '切换语言',

    'submit.title': '提交开源项目',
    'submit.subtitle': '推荐值得收录的 GitHub 仓库，审核后会进入采集和内容生成流程。',
    'submit.repoLabel': 'GitHub 仓库',
    'submit.repoPlaceholder': 'https://github.com/owner/repo',
    'submit.repoRequired': '请填写 GitHub 仓库地址',
    'submit.repoInvalid': '请输入有效的 GitHub 仓库地址，例如 https://github.com/owner/repo',
    'submit.repoHint': '只接受 github.com 上的公开仓库，形如 https://github.com/owner/repo',
    'submit.reasonLabel': '推荐理由',
    'submit.reasonPlaceholder': '可选：项目亮点、适合主题或使用场景',
    'submit.submit': '提交',
    'submit.submitting': '提交中…',
    'submit.successTitle': '已收到，审核通过后会出现在站点上',
    'submit.successBody': '你还可以继续推荐其他仓库。',
    'submit.again': '再提交一个',
    'submit.errorFallback': '提交失败，请稍后重试',
    'submit.networkError': '无法连接服务端，请确认 API 已启动',
  },
  'zh-TW': {
    'nav.home': '首頁',
    'nav.daily': '每日情報',
    'nav.rankings': '排行榜',
    'nav.topics': '主題榜',
    'nav.projects': 'GitHub 專案',
    'nav.agents': 'AI Agent',
    'nav.models': '大型模型',
    'nav.devTest': '開發與測試',
    'nav.productDesign': '產品設計',
    'nav.compare': '專案比較',
    'nav.methodology': '演算法與口徑',
    'nav.submit': '提交專案',

    'lang.label': '語言',
    'lang.menu': '切換語言',

    'submit.title': '提交開源專案',
    'submit.subtitle': '推薦值得收錄的 GitHub 儲存庫，審核後會進入擷取與內容生成流程。',
    'submit.repoLabel': 'GitHub 儲存庫',
    'submit.repoPlaceholder': 'https://github.com/owner/repo',
    'submit.repoRequired': '請填寫 GitHub 儲存庫位址',
    'submit.repoInvalid': '請輸入有效的 GitHub 儲存庫位址，例如 https://github.com/owner/repo',
    'submit.repoHint': '只接受 github.com 上的公開儲存庫，格式如 https://github.com/owner/repo',
    'submit.reasonLabel': '推薦理由',
    'submit.reasonPlaceholder': '選填：專案亮點、適合主題或使用場景',
    'submit.submit': '提交',
    'submit.submitting': '提交中…',
    'submit.successTitle': '已收到，審核通過後會出現在網站上',
    'submit.successBody': '你也可以繼續推薦其他儲存庫。',
    'submit.again': '再提交一個',
    'submit.errorFallback': '提交失敗，請稍後再試',
    'submit.networkError': '無法連線至伺服器，請確認 API 已啟動',
  },
  en: {
    'nav.home': 'Home',
    'nav.daily': 'Daily Briefing',
    'nav.rankings': 'Rankings',
    'nav.topics': 'Topics',
    'nav.projects': 'GitHub Projects',
    'nav.agents': 'AI Agents',
    'nav.models': 'LLMs',
    'nav.devTest': 'Dev & Testing',
    'nav.productDesign': 'Product Design',
    'nav.compare': 'Comparisons',
    'nav.methodology': 'Methodology',
    'nav.submit': 'Submit a project',

    'lang.label': 'Language',
    'lang.menu': 'Switch language',

    'submit.title': 'Submit an open-source project',
    'submit.subtitle':
      'Recommend a GitHub repository worth covering. Approved entries enter our collection and content pipeline.',
    'submit.repoLabel': 'GitHub repository',
    'submit.repoPlaceholder': 'https://github.com/owner/repo',
    'submit.repoRequired': 'Please enter the GitHub repository URL',
    'submit.repoInvalid': 'Enter a valid GitHub repository URL, e.g. https://github.com/owner/repo',
    'submit.repoHint': 'Public repositories on github.com only, in the form https://github.com/owner/repo',
    'submit.reasonLabel': 'Why recommend it',
    'submit.reasonPlaceholder': 'Optional: highlights, a fitting topic, or use cases',
    'submit.submit': 'Submit',
    'submit.submitting': 'Submitting…',
    'submit.successTitle': 'Received. It will appear on the site once approved.',
    'submit.successBody': 'You can keep recommending other repositories.',
    'submit.again': 'Submit another',
    'submit.errorFallback': 'Submission failed. Please try again later.',
    'submit.networkError': 'Cannot reach the server. Check that the API is running.',
  },
  ja: {
    'nav.home': 'ホーム',
    'nav.daily': 'デイリー情報',
    'nav.rankings': 'ランキング',
    'nav.topics': 'トピックランキング',
    'nav.projects': 'GitHub プロジェクト',
    'nav.agents': 'AI エージェント',
    'nav.models': '大規模モデル',
    'nav.devTest': '開発・テスト',
    'nav.productDesign': 'プロダクトデザイン',
    'nav.compare': 'プロジェクト比較',
    'nav.methodology': 'アルゴリズムと評価基準',
    'nav.submit': 'プロジェクトを投稿',

    'lang.label': '言語',
    'lang.menu': '言語を切り替え',

    'submit.title': 'オープンソースプロジェクトを投稿',
    'submit.subtitle':
      '掲載する価値のある GitHub リポジトリを推薦してください。承認後、収集とコンテンツ生成の対象になります。',
    'submit.repoLabel': 'GitHub リポジトリ',
    'submit.repoPlaceholder': 'https://github.com/owner/repo',
    'submit.repoRequired': 'GitHub リポジトリの URL を入力してください',
    'submit.repoInvalid': '有効な GitHub リポジトリ URL を入力してください（例：https://github.com/owner/repo）',
    'submit.repoHint': 'github.com の公開リポジトリのみ受け付けます（https://github.com/owner/repo の形式）',
    'submit.reasonLabel': '推薦理由',
    'submit.reasonPlaceholder': '任意：プロジェクトの見どころ、適したトピックや利用シーン',
    'submit.submit': '送信',
    'submit.submitting': '送信中…',
    'submit.successTitle': '受け付けました。承認後にサイトへ掲載されます。',
    'submit.successBody': '引き続き他のリポジトリも推薦できます。',
    'submit.again': 'もう一件送信',
    'submit.errorFallback': '送信に失敗しました。しばらくしてから再度お試しください。',
    'submit.networkError': 'サーバーに接続できません。API が起動しているか確認してください。',
  },
  ru: {
    'nav.home': 'Главная',
    'nav.daily': 'Ежедневная сводка',
    'nav.rankings': 'Рейтинги',
    'nav.topics': 'Темы',
    'nav.projects': 'Проекты GitHub',
    'nav.agents': 'ИИ-агенты',
    'nav.models': 'Большие модели',
    'nav.devTest': 'Разработка и тесты',
    'nav.productDesign': 'Продуктовый дизайн',
    'nav.compare': 'Сравнение проектов',
    'nav.methodology': 'Методология',
    'nav.submit': 'Предложить проект',

    'lang.label': 'Язык',
    'lang.menu': 'Сменить язык',

    'submit.title': 'Предложить проект с открытым кодом',
    'submit.subtitle':
      'Рекомендуйте репозиторий GitHub, достойный публикации. После проверки он попадёт в сбор данных и генерацию контента.',
    'submit.repoLabel': 'Репозиторий GitHub',
    'submit.repoPlaceholder': 'https://github.com/owner/repo',
    'submit.repoRequired': 'Укажите URL репозитория GitHub',
    'submit.repoInvalid':
      'Введите корректный URL репозитория GitHub, например https://github.com/owner/repo',
    'submit.repoHint':
      'Принимаются только публичные репозитории на github.com в формате https://github.com/owner/repo',
    'submit.reasonLabel': 'Причина рекомендации',
    'submit.reasonPlaceholder': 'Необязательно: чем интересен проект, подходящая тема или сценарии использования',
    'submit.submit': 'Отправить',
    'submit.submitting': 'Отправка…',
    'submit.successTitle': 'Получено. После проверки проект появится на сайте.',
    'submit.successBody': 'Можно предложить ещё один репозиторий.',
    'submit.again': 'Отправить ещё',
    'submit.errorFallback': 'Не удалось отправить. Попробуйте позже.',
    'submit.networkError': 'Не удаётся связаться с сервером. Убедитесь, что API запущен.',
  },
  vi: {
    'nav.home': 'Trang chủ',
    'nav.daily': 'Bản tin hằng ngày',
    'nav.rankings': 'Bảng xếp hạng',
    'nav.topics': 'Chủ đề',
    'nav.projects': 'Dự án GitHub',
    'nav.agents': 'AI Agent',
    'nav.models': 'Mô hình lớn',
    'nav.devTest': 'Phát triển & Kiểm thử',
    'nav.productDesign': 'Thiết kế sản phẩm',
    'nav.compare': 'So sánh dự án',
    'nav.methodology': 'Phương pháp & Tiêu chí',
    'nav.submit': 'Gửi dự án',

    'lang.label': 'Ngôn ngữ',
    'lang.menu': 'Đổi ngôn ngữ',

    'submit.title': 'Đề xuất dự án mã nguồn mở',
    'submit.subtitle':
      'Đề xuất một kho GitHub đáng được đưa vào danh mục. Sau khi duyệt, kho sẽ được thu thập và tạo nội dung.',
    'submit.repoLabel': 'Kho GitHub',
    'submit.repoPlaceholder': 'https://github.com/owner/repo',
    'submit.repoRequired': 'Vui lòng nhập URL kho GitHub',
    'submit.repoInvalid': 'Nhập URL kho GitHub hợp lệ, ví dụ https://github.com/owner/repo',
    'submit.repoHint': 'Chỉ nhận kho công khai trên github.com, dạng https://github.com/owner/repo',
    'submit.reasonLabel': 'Lý do đề xuất',
    'submit.reasonPlaceholder': 'Không bắt buộc: điểm nổi bật, chủ đề phù hợp hoặc tình huống sử dụng',
    'submit.submit': 'Gửi',
    'submit.submitting': 'Đang gửi…',
    'submit.successTitle': 'Đã nhận. Kho sẽ xuất hiện trên trang sau khi được duyệt.',
    'submit.successBody': 'Bạn có thể tiếp tục đề xuất kho khác.',
    'submit.again': 'Đề xuất thêm',
    'submit.errorFallback': 'Gửi thất bại. Vui lòng thử lại sau.',
    'submit.networkError': 'Không kết nối được máy chủ. Hãy kiểm tra API đã chạy chưa.',
  },
}

function isLocaleCode(value: unknown): value is LocaleCode {
  return locales.some((option) => option.code === value)
}

export function readLocale(): LocaleCode {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (isLocaleCode(stored)) return stored
  } catch {
    // Private mode / blocked storage: fall through to the default.
  }
  return DEFAULT_LOCALE
}

export const localeSignal = ref<LocaleCode>(readLocale())

export function setLocale(code: LocaleCode): void {
  if (!isLocaleCode(code)) return
  localeSignal.value = code
  try {
    localStorage.setItem(STORAGE_KEY, code)
  } catch {
    // The locale still applies for this page view.
  }
}

/** Look up copy for the active locale, falling back to the zh-CN string. */
export function t(key: string): string {
  return messages[localeSignal.value][key] ?? messages[DEFAULT_LOCALE][key] ?? key
}

export function localeName(code: LocaleCode): string {
  return locales.find((option) => option.code === code)?.name ?? code
}
