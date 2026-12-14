# Tensor I.F. author skills

Agent skills for creating interactive-fiction stories on [Tensor I.F.](https://if.tensorhub.art). Install them into Claude Code, Codex, Cursor, OpenCode, Gemini CLI or any other agent supported by the [`skills` CLI](https://github.com/vercel-labs/skills), then ask your agent to make a story.

[English](#english) · [简体中文](#简体中文) · [繁體中文](#繁體中文) · [日本語](#日本語) · [한국어](#한국어)

| Skill | What it does |
|-|-|
| `tensor-if-author` | Takes you from an idea to a `.charx` file that imports and plays as is: gameplay design, setting, characters, openings, lorebook, a rules layer (numbers, dice, events, buttons), custom components and Lua scripts. Includes two complete example stories, a validator / packer and an offline checker. |

## English

### Install

You need Node.js (for `npx`) and Python 3.

```bash
npx skills add IntoFiction/author-skills --skill tensor-if-author
```

The CLI asks which agents to install for and whether to install into the current project or globally. To skip the questions:

```bash
npx skills add IntoFiction/author-skills --skill tensor-if-author -a claude-code      # this project, Claude Code
npx skills add IntoFiction/author-skills --skill tensor-if-author -a claude-code -g   # all your projects
npx skills add IntoFiction/author-skills --skill tensor-if-author -a codex -a cursor  # other agents
```

Installing from a downloaded copy works the same way: `npx skills add ./author-skills --skill tensor-if-author`.

### Use

Open your agent in an empty folder and say what you want, in your own language:

> Make a Tensor I.F. story: a detective mystery in a 1920s harbour town, with a clue board.

The agent works in stages (design → writing → mechanics → assets → validation → packing) and asks you to confirm each one. It speaks your language; the story can be in English, Simplified Chinese, Traditional Chinese, Japanese or Korean.

At the end you get `<title>.charx`. On [if.tensorhub.art](https://if.tensorhub.art) open **My stories → New story → Import a character card**, upload the file, wait a few minutes, then test play the draft before publishing.

### What the agent needs on your machine

| Tool | Used for | Required |
|-|-|-|
| Python 3 | `pack.py`: validates the card and writes the `.charx` | Yes |
| Node.js 18+ | `check.mjs`: runs the Lua script and display regexes offline. On first use the agent runs `npm install` in the skill's `scripts/` folder (one package, the Lua engine) | For stories with Lua or custom components |
| `luac` 5.4 | Lua syntax check inside `pack.py` | Optional |

### Update and remove

```bash
npx skills update tensor-if-author
npx skills remove tensor-if-author
```

### Notes

- Use only text and pictures you made or have the rights to.
- The offline checks catch structural and scripting mistakes. Whether the story plays well is settled by test play on the site.
- The example pictures are placeholders.

## 简体中文

用来在 [Tensor I.F.](https://if.tensorhub.art) 上创作互动剧本的 Agent 技能。装进 Claude Code、Codex、Cursor、OpenCode、Gemini CLI 等（[`skills` CLI](https://github.com/vercel-labs/skills) 支持的 Agent 都可以），然后直接让 Agent 帮你做剧本。

**安装**（需要 Node.js 和 Python 3）：

```bash
npx skills add IntoFiction/author-skills --skill tensor-if-author
# 指定 Agent / 全局安装：
npx skills add IntoFiction/author-skills --skill tensor-if-author -a claude-code -g
```

**使用**：在一个空目录里打开 Agent，用中文说出你想做的剧本，例如「做一个 Tensor I.F. 剧本：民国港口的悬疑故事，带线索板」。Agent 会分阶段推进（玩法设计 → 写作 → 机制 → 素材 → 校验 → 打包），每个阶段等你确认。剧本语言可以是简体中文、繁体中文、英文、日文或韩文。

**导入**：拿到 `<标题>.charx` 后，在 [if.tensorhub.art](https://if.tensorhub.art) 打开 **我的剧本 → 新建剧本 → 导入角色卡**，上传文件，等几分钟，先试玩草稿再发布。

**本机需要**：Python 3（必需，校验和打包）；Node.js 18+（带 Lua 或自定义组件的剧本需要，首次使用时 Agent 会在技能的 `scripts/` 目录里执行 `npm install`）；`luac` 5.4（可选）。

**更新 / 卸载**：`npx skills update tensor-if-author`、`npx skills remove tensor-if-author`。

只使用你自己创作或已获授权的文字和图片。示例里的图片是占位图。

## 繁體中文

用來在 [Tensor I.F.](https://if.tensorhub.art) 上創作互動劇本的 Agent 技能。安裝到 Claude Code、Codex、Cursor、OpenCode、Gemini CLI 等（[`skills` CLI](https://github.com/vercel-labs/skills) 支援的 Agent 都可以），然後直接請 Agent 幫你做劇本。

**安裝**（需要 Node.js 和 Python 3）：

```bash
npx skills add IntoFiction/author-skills --skill tensor-if-author
# 指定 Agent／全域安裝：
npx skills add IntoFiction/author-skills --skill tensor-if-author -a claude-code -g
```

**使用**：在一個空資料夾裡開啟 Agent，用中文說出你想做的劇本，例如「做一個 Tensor I.F. 劇本：民國港口的懸疑故事，附線索板」。Agent 會分階段進行（玩法設計 → 寫作 → 機制 → 素材 → 驗證 → 打包），每個階段等你確認。劇本語言可以是繁體中文、簡體中文、英文、日文或韓文。

**匯入**：拿到 `<標題>.charx` 後，在 [if.tensorhub.art](https://if.tensorhub.art) 開啟 **我的劇本 → 新建劇本 → 匯入角色卡**，上傳檔案，等幾分鐘，先試玩草稿再發布。

**本機需要**：Python 3（必要，驗證與打包）；Node.js 18+（含 Lua 或自訂元件的劇本需要，首次使用時 Agent 會在技能的 `scripts/` 資料夾裡執行 `npm install`）；`luac` 5.4（選用）。

**更新／移除**：`npx skills update tensor-if-author`、`npx skills remove tensor-if-author`。

只使用你自己創作或已取得授權的文字和圖片。範例裡的圖片是佔位圖。

## 日本語

[Tensor I.F.](https://if.tensorhub.art) でインタラクティブなストーリーを作るためのエージェントスキルです。Claude Code、Codex、Cursor、OpenCode、Gemini CLI など、[`skills` CLI](https://github.com/vercel-labs/skills) が対応するエージェントにインストールして、ストーリー作りを頼むだけで使えます。

**インストール**（Node.js と Python 3 が必要です）：

```bash
npx skills add IntoFiction/author-skills --skill tensor-if-author
# エージェントを指定する／グローバルに入れる：
npx skills add IntoFiction/author-skills --skill tensor-if-author -a claude-code -g
```

**使い方**：空のフォルダでエージェントを開き、作りたいストーリーを日本語で伝えます。例：「Tensor I.F. のストーリーを作って。1920 年代の港町が舞台のミステリーで、手がかりボード付き」。エージェントは段階ごとに進め（ゲーム設計 → 執筆 → 仕組み → 素材 → 検証 → パッケージ化）、各段階で確認を求めます。ストーリーの言語は日本語、英語、簡体字中国語、繁体字中国語、韓国語から選べます。

**インポート**：できあがった `<タイトル>.charx` を、[if.tensorhub.art](https://if.tensorhub.art) の **マイストーリー → 新しいストーリー → キャラクターカードを取り込む** からアップロードします。数分待ち、公開する前に下書きをテストプレイしてください。

**必要なもの**：Python 3（必須。検証とパッケージ化）、Node.js 18 以上（Lua やカスタム部品を使うストーリーで必要。初回はエージェントがスキルの `scripts/` フォルダで `npm install` を実行します）、`luac` 5.4（任意）。

**更新と削除**：`npx skills update tensor-if-author`、`npx skills remove tensor-if-author`。

自分で作った、または権利を持っている文章と画像だけを使ってください。サンプルの画像は仮のものです。

## 한국어

[Tensor I.F.](https://if.tensorhub.art)에서 인터랙티브 스토리를 만들기 위한 에이전트 스킬입니다. Claude Code, Codex, Cursor, OpenCode, Gemini CLI 등 [`skills` CLI](https://github.com/vercel-labs/skills)가 지원하는 에이전트에 설치한 뒤, 스토리를 만들어 달라고 요청하면 됩니다.

**설치** (Node.js와 Python 3 필요):

```bash
npx skills add IntoFiction/author-skills --skill tensor-if-author
# 에이전트 지정 / 전역 설치:
npx skills add IntoFiction/author-skills --skill tensor-if-author -a claude-code -g
```

**사용법**: 빈 폴더에서 에이전트를 열고, 만들고 싶은 스토리를 한국어로 말하세요. 예: "Tensor I.F. 스토리를 만들어 줘. 1920년대 항구 도시의 미스터리이고, 단서 보드가 있어." 에이전트는 단계별로 진행하며(게임 설계 → 집필 → 메커니즘 → 에셋 → 검증 → 패키징) 단계마다 확인을 받습니다. 스토리 언어는 한국어, 영어, 중국어 간체, 중국어 번체, 일본어 중에서 고를 수 있습니다.

**가져오기**: 완성된 `<제목>.charx`를 [if.tensorhub.art](https://if.tensorhub.art)의 **내 스토리 → 새 스토리 → 캐릭터 카드 가져오기**에서 업로드합니다. 몇 분 기다린 뒤, 공개하기 전에 초안을 테스트 플레이하세요.

**필요한 도구**: Python 3(필수, 검증과 패키징), Node.js 18 이상(Lua나 커스텀 컴포넌트를 쓰는 스토리에 필요. 처음 사용할 때 에이전트가 스킬의 `scripts/` 폴더에서 `npm install`을 실행합니다), `luac` 5.4(선택).

**업데이트 / 제거**: `npx skills update tensor-if-author`, `npx skills remove tensor-if-author`.

직접 만들었거나 사용 권한이 있는 글과 이미지만 사용하세요. 예제 이미지는 임시 이미지입니다.
