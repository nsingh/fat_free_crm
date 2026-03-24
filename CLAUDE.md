# Fat Free CRM - AI Assistant Guide

## Project Overview

Fat Free CRM is an open source Ruby on Rails CRM (Customer Relationship Management) platform. It manages accounts, contacts, leads, opportunities, campaigns, and tasks with activity tracking, user permissions, and collaboration features.

- **License:** GNU Affero General Public License v3 (AGPL)
- **Framework:** Ruby on Rails 2.3.2
- **Ruby:** 1.8.6, 1.8.7, or 1.9.1

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Framework | Rails 2.3.2 |
| Authentication | Authlogic (acts_as_authentic) |
| Testing | RSpec (via vendor/plugins/rspec) |
| Pagination | will_paginate |
| Soft Delete | acts_as_paranoid |
| Frontend | Prototype JS, SASS |
| Demo Data | Faker gem |
| CLI Utilities | Highline gem |

## Repository Structure

```
fat_free_crm/
├── app/
│   ├── controllers/        # RESTful controllers
│   │   └── admin/          # Admin-specific controllers
│   ├── models/             # ActiveRecord models
│   ├── views/              # ERB templates
│   ├── helpers/            # View helpers
│   │   └── admin/
│   └── stylesheets/        # SASS source files
├── config/
│   ├── environment.rb      # Rails bootstrap & gem config
│   ├── routes.rb           # URL routing
│   ├── settings.yml        # Default application settings
│   ├── database.mysql.yml  # MySQL config template
│   ├── database.sqlite.yml # SQLite config template
│   ├── initializers/       # Boot-time initializers
│   ├── environments/       # Per-environment config
│   └── locales/            # i18n translation files
├── db/
│   └── migrate/            # Numbered (not timestamped) migrations
├── lib/
│   ├── fat_free_crm/       # Core library code
│   └── tasks/              # Custom rake tasks
├── public/
│   ├── javascripts/        # Prototype + app JS
│   ├── stylesheets/        # Compiled CSS
│   └── avatars/            # User/entity avatars
├── spec/                   # RSpec test suite
│   ├── models/
│   ├── controllers/
│   ├── views/
│   ├── helpers/
│   ├── shared/             # Shared example groups
│   ├── fixtures/           # YAML test fixtures
│   └── spec_helper.rb
├── vendor/
│   ├── plugins/            # Rails plugins (rspec, will_paginate, etc.)
│   └── gems/               # Vendored gems
└── script/                 # Rails scripts (server, console, generate)
```

## Database Setup

The project supports **MySQL** (recommended) and **SQLite**:

```bash
# MySQL setup
cp config/database.mysql.yml config/database.yml
# Edit config/database.yml with your credentials, then:
rake db:create
rake crm:setup         # Creates tables and loads default settings

# SQLite setup
cp config/database.sqlite.yml config/database.yml
rake db:create
rake crm:setup
```

Database environments: `development`, `test`, `production`
Default DB names: `fat_free_crm_{environment}`

**Note:** Migrations use sequential numeric naming (e.g., `001_`, `002_`), not timestamped names. The schema format is SQL (`config.active_record.schema_format = :sql`).

## Development Workflow

### Starting the Application

```bash
./script/server           # Start development server at http://localhost:3000
./script/console          # Rails REPL
./script/generate         # Code generators
```

### Loading Data

```bash
rake crm:setup            # Set up database with default settings
rake crm:setup:admin      # Interactively create admin user
rake crm:demo:load        # Load demo data (fixtures + settings)
rake crm:demo:reload      # Reset and reload demo data
rake crm:settings:load    # Load default settings from config/settings.yml
```

**Demo user credentials:**
Usernames: `aaron`, `ben`, `cindy`, `dan`, `emily`, `frank`, `george`, `heather`
Password: same as username

## Running Tests

```bash
rake spec                 # Run all specs (default)
rake spec:models          # Model specs only
rake spec:controllers     # Controller specs only
rake spec:views           # View specs only
rake spec:helpers         # Helper specs only
rake spec:rcov            # Specs with RCov coverage report
rake spec:doc             # Print specdoc format output
rake spec:db:fixtures:load # Load fixtures into test database
```

Test configuration: `spec/spec_helper.rb`, `spec/spec.opts`
Factories: `spec/factories.rb` (Factory Girl)

### Test Helper Methods (spec_helper.rb)

```ruby
login(user_stubs, session_stubs)  # Log in a user
logout()                           # Log out
current_user()                     # Get current user
set_current_tab(tab)               # Set active navigation tab
stub_task(view)                    # Create a stub task for view specs
```

## Core Domain Models

### Key Models and Relationships

| Model | Belongs To | Has Many |
|-------|-----------|---------|
| `User` | — | accounts, campaigns, leads, contacts, opportunities, activities, permissions, preferences, avatars |
| `Account` | user, assignee (User) | contacts (via account_contacts), opportunities, tasks, activities, comments |
| `Contact` | user, lead, assignee | accounts (via account_contacts), opportunities, tasks, activities |
| `Lead` | user, campaign, assignee | tasks, activities; has_one contact |
| `Opportunity` | user, account, campaign, assignee | contacts (via contact_opportunities), tasks, activities |
| `Campaign` | user, assignee | leads, opportunities, tasks, activities |
| `Task` | user, assignee, completor (User), asset (polymorphic) | activities |
| `Activity` | user, subject (polymorphic) | — |
| `Comment` | user, commentable (polymorphic) | activities |

### Join Models

- `AccountContact` — links accounts ↔ contacts
- `AccountOpportunity` — links accounts ↔ opportunities
- `ContactOpportunity` — links contacts ↔ opportunities

### Supporting Models

- `Avatar` — polymorphic image storage
- `Permission` — access control (private/shared/public)
- `Preference` — per-user settings
- `Setting` — application-wide settings
- `Notifier` — email notification mailer

## Controllers

### Standard Controllers (RESTful CRUD)

- `AccountsController`, `CampaignsController`, `ContactsController`
- `LeadsController`, `OpportunitiesController`, `TasksController`
- `UsersController`, `CommentsController`, `HomeController`
- `AuthenticationsController`, `PasswordsController`

### Admin Controllers (`app/controllers/admin/`)

- `Admin::UsersController` — user management (suspend, reactivate, confirm)
- `Admin::SettingsController` — application settings
- `Admin::PluginsController` — plugin management

### Authentication Pattern

```ruby
# ApplicationController before filters
before_filter :require_user     # Redirects to login if not authenticated
before_filter :require_no_user  # Redirects away if already authenticated

# Current user access
current_user          # Returns authenticated User object
current_user_session  # Returns Authlogic session object
User.current_user     # Class-level accessor used in models/observers
```

### Common Controller Actions

Beyond standard CRUD, controllers implement:
- `search` — Live search/filter
- `auto_complete` — Ajax autocomplete suggestions
- `redraw` — Re-render list partial
- `convert` / `promote` / `reject` — Lead lifecycle actions
- `complete` — Task completion
- `suspend` / `reactivate` — User account management

## Key Conventions

### Code Style

- 2-space indentation (Ruby and ERB)
- CamelCase for class names, `snake_case` for methods/variables/files
- Model files include schema annotations in comments at the top
- Section headers use `# -----` separator comments

### Model Conventions

- Use `acts_as_paranoid` for soft-deletes on main entities (Account, Contact, Lead, Opportunity, Campaign)
- Use `acts_as_commentable` for entities that support comments
- Use `uses_user_permissions` for access-controlled entities
- Named scopes: `created_by(user)`, `assigned_to(user)`
- `simple_column_search` for search functionality

### Activity Logging

Activities are auto-logged via the `ActivityObserver`. Models that track activities include a `has_many :activities` association. The `Activity` model provides class methods:

```ruby
Activity.log(user, subject, :created)   # Log an event
Activity.log(user, subject, :updated)
Activity.log(user, subject, :viewed)
Activity.log(user, subject, :deleted)
```

### Permission Model

Entities have an `access` field with values:
- `"Private"` — visible only to owner
- `"Shared"` — visible to specific users (via `Permission` records)
- `"Lead"` — inherits from lead (for converted contacts/opportunities)

### Routes

The app uses RESTful routes (`map.resources`) with nested resources for comments and tasks. Admin routes are namespaced under `/admin`.

## Configuration Files

### config/settings.yml

Default application settings loaded by `rake crm:settings:load`. Modify this to change defaults for currency, locale, visibility, etc.

### config/initializers/fat_free_crm.rb

Main application initializer. Configures:
- SASS compilation settings
- Date/time formats
- Pagination defaults (results per page)

### config/initializers/session_store.rb

Cookie-based session configuration with a 64-character secret key.

## Plugins (vendor/plugins/)

Key plugins bundled with the application:

| Plugin | Purpose |
|--------|---------|
| `rspec` | BDD testing framework |
| `will_paginate` | Pagination helper |
| `acts_as_paranoid` | Soft delete |
| Additional | See vendor/plugins/ directory |

## Common Gotchas

1. **No timestamped migrations** — Use sequential numeric prefixes (`023_`, `024_`) when adding migrations, not Rails default timestamps.
2. **Schema format is SQL** — Run `rake db:structure:dump` instead of `rake db:schema:dump`.
3. **Sessions stored in DB** — Run `rake db:sessions:create` if session table is missing.
4. **MySQL UUID support** — UUIDs only work with MySQL 5+; SQLite uses standard integer IDs.
5. **SASS compilation** — Stylesheets in `app/stylesheets/` must be compiled; the initializer handles this automatically in development.
6. **User.current_user** — Set in ApplicationController before filters; required by models/observers for activity tracking.
7. **IE not supported** — The application targets Firefox and Safari only.

## Adding New Features

### New Model

1. Generate migration: `./script/generate migration AddFooModel`
2. Use sequential numeric naming in `db/migrate/`
3. Add `acts_as_paranoid` if soft-delete is needed
4. Add `acts_as_commentable` if comments are needed
5. Add `uses_user_permissions` if access control is needed
6. Write model spec in `spec/models/foo_spec.rb`
7. Add factory in `spec/factories.rb`

### New Controller

1. Generate: `./script/generate controller Foos`
2. Add `before_filter :require_user` for authentication
3. Use RESTful routes in `config/routes.rb`: `map.resources :foos`
4. Write controller spec in `spec/controllers/foos_controller_spec.rb`

### New Admin Feature

Place controllers in `app/controllers/admin/` inheriting from `Admin::ApplicationController`. Add admin routes under the `:admin` namespace in `config/routes.rb`.
