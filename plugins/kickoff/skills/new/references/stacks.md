# Stacks and layouts

Starting points, not rules. What the user wants and already knows comes first. Check names, versions,
and generator options in the official documentation, because they change.

## Defaults

| Kind | Default | Consider instead |
| --- | --- | --- |
| Content website | Astro | Plain HTML and CSS for a page or two |
| Web app, mostly behind a login | React with Vite and TypeScript, and a separate API | Vue or Svelte, if they know it |
| Web app that needs SEO or server rendering | Next.js with TypeScript | SvelteKit, Nuxt, or React Router |
| Web app with many forms and an admin area | Django | Rails or Laravel |
| API in Python | FastAPI with uv | Django REST framework, with an admin area |
| API in TypeScript | Fastify or Hono | NestJS, for a large team that wants fixed structure |
| Small tool in Node.js | Plain JavaScript or TypeScript, with Node's own test runner | |
| API in Go | The standard `net/http` | chi, for many routes and middleware |
| API in Java or C# | Spring Boot, or ASP.NET Core | |
| CLI | The language its users have; Go or Rust for a single binary | Python with uv, or Node.js |
| Library | The language of those who will use it | |
| Mobile app | React Native with Expo | Flutter; Swift or Kotlin for one platform |
| Data or machine learning | Python with uv, notebooks apart from the package | |

**Storage:** none if files or memory will do. SQLite if everything runs on one machine with a disk
that is kept, even with many users. PostgreSQL for several servers, hosting without such a disk, or
many writes at once. Another kind of database only for a need that PostgreSQL can't meet. If there is
a database, set up migrations, even if the user will write the first table.

**Login:** the framework's own solution, a maintained library, or a hosted service. Never write
password or token handling from scratch.

## Generators

| Stack | Official start |
| --- | --- |
| Vite | `create-vite` |
| Next.js | `create-next-app` |
| Astro | `create-astro` |
| SvelteKit | `sv create` |
| Nuxt | `create-nuxt` |
| Expo | `create-expo-app` |
| Python | `uv init`, with `--package` for a library or CLI |
| Django | `django-admin startproject` |
| Go | `go mod init`, then add the files by hand |
| Rust | `cargo new`, with `--lib` for a library |
| Rails | `rails new` |
| Laravel | `laravel new` |
| Spring Boot | start.spring.io |
| .NET | `dotnet new` |
| Flutter | `flutter create` |

Fastify, Hono, and FastAPI need only a few files, so writing them by hand is fine.

## Usual tools

| Language | Packages | Lint and format | Types | Tests |
| --- | --- | --- | --- | --- |
| TypeScript | The one installed; npm if in doubt | ESLint and Prettier, or Biome | `strict` in `tsconfig.json` | Vitest; Playwright for the browser |
| Python | uv | Ruff | mypy or Pyright | pytest |
| Go | Go modules | `gofmt`, `go vet`, golangci-lint | built in | `go test` |
| Rust | Cargo | rustfmt, Clippy | built in | `cargo test` |

If the generator already sets up one of these, keep its choice.

## Layouts

Use these only where the framework has no layout of its own. Create a folder when its first file
exists.

An API or service, grouped by feature:

```text
src/
|-- main            # Starts the server, nothing else
|-- config          # Reads and checks the environment
|-- orders/         # One folder per feature: routes, logic, storage
`-- shared/         # Only what two features really use
tests/
```

A single-page web app:

```text
src/
|-- main            # Entry point
|-- app/            # Routes, layout, providers
|-- features/       # One folder per feature: components, state, API calls
`-- components/     # Used by several features
```

A Python package or CLI:

```text
pyproject.toml
src/<package>/
|-- __init__.py
|-- cli.py          # Arguments and output only
`-- ...             # The logic, without printing
tests/
```

A Go program:

```text
go.mod
cmd/<name>/main.go  # Flags and startup only; a small tool can have main.go at the top instead
internal/<feature>/ # The logic, with its tests next to it
```

A front end and an API in one repository, if both are needed from the first day:

```text
apps/
|-- web/
`-- api/
packages/           # Only when both really share code
```
