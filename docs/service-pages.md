# Контент страниц услуг

## Статус и источник контракта

Этап A: сверено 15 активных views, их constants и types в локальном
`alexa-webapp`, commit `06771e5760b21f3daf14475d0eeedfabf8e34ef8`.
Этап B реализован: модели, Unfold, selector, typed API и тесты adult-therapy.
Этапы C/D (остальные 14 страниц и их специальные секции) ещё не реализованы.
Из этапа E готовы инициализация черновиков и инструкция заполнения пилота.
Определения ниже — целевой контракт; наличие записи в реестре ещё не означает
готовность публичного контента или доступность нового endpoint.

Реестр `apps/pages/registry.py` различает API key, публичный path и relation_slug.
Все 15 relation_slug побайтно совпадают с frontend `RELATION_SLUGS.landyshevaya`.
SEO остаётся в 15 прежних singleton-моделях; главные Ландышевой и Волкова
сохраняют прежние метаданные. Совместимый импорт `pages.api.PAGE_META_MODELS` сохранён.

## Матрица страниц

Q quadro; S sticky; D diagnostics; L sliders; BA before/after; C certificates;
P doctors header; A appointment; I info tabs; IM implants; H hero;
W child includes; R recommendations; F first visit; T treatment tabs.
Порядок секций задаёт frontend. Порядок элементов и активность — CMS.

| API key | Публичный путь /landyshevaya/ | Секции | Ключи слайдеров в существующем layout | Вкладки |
|---|---|---|---|---|
| adult-consultation | konsultaciya-stomatologa | Q S D C L P A | first third second | — |
| adult-therapy | terapiya-vz | Q S D L BA P A | first second third | — |
| adult-hygiene | gigiena-i-profilaktika-vz | Q S D BA L P A | first second third | — |
| adult-orthodontics | ortodontiya-vz | Q S I C D L BA P A | first second third fourth | braces, eliners |
| adult-orthopedics | ortopediya-vz | Q S D C L P A | first third fourth fifth | — |
| adult-surgery-and-implantation | hirurgiya-i-implantaciya | Q S IM C L P A | first second third | — |
| adult-gnathology | gnatologiya | Q S D L P A | first second third | — |
| adult-periodontology | parodontologiya | Q S D BA L P A | first second third | — |
| adult-treatment-during-sleep | lechenie-vo-sne-vz | Q I C L P A | first second third | narkoz, sedaciya |
| pediatric-consultation | konsultaciya-detskogo-stomatologa | H W R F C P A | — | — |
| pediatric-therapy | detskaya-terapiya | H W R BA C P A | — | — |
| pediatric-hygiene | gigiena-i-profilaktika | H W R BA C P A | — | — |
| pediatric-orthodontics | ortodontiya | H W T BA P A | — | brackets, eliners |
| pediatric-surgery-and-implantation | detskaya-hirurgiya | H W R C P A | — | — |
| pediatric-treatment-during-sleep | lechenie-vo-sne | H W T BA C P A | — | sedation, narkoz |

### Relation slug для doctors/promotions

| API key | PagesModel.slug |
|---|---|
| adult-consultation | landyishevaya-konsultatsiya-stomatologa |
| adult-therapy | landyishevaya-vzroslaya-terapiya |
| adult-hygiene | landyishevaya-vzroslaya-gigiena-i-profilaktika |
| adult-orthodontics | landyishevaya-vzroslaya-ortodontiya |
| adult-orthopedics | landyishevaya-vzroslaya-ortopediya |
| adult-surgery-and-implantation | landyishevaya-hirurgiya-i-implantatsiya |
| adult-gnathology | landyishevaya-gnatologiya |
| adult-periodontology | landyishevaya-parodontologiya |
| adult-treatment-during-sleep | landyishevaya-vzrosloe-lechenie-vo-sne |
| pediatric-consultation | landyishevaya-konsultatsiya-detskogo-stomatologa |
| pediatric-therapy | landyishevaya-detskaya-terapiya |
| pediatric-hygiene | landyishevaya-detskaya-gigiena-i-profilaktika |
| pediatric-orthodontics | landyishevaya-detskaya-ortodontiya |
| pediatric-surgery-and-implantation | landyishevaya-detskaya-hirurgiya |
| pediatric-treatment-during-sleep | landyishevaya-detskoe-lechenie-vo-sne |

## Карта widget props → модель → schema

Имена моделей/схем — целевые, пока соответствующий этап не реализован.
Для пилота фактические модели находятся в pages/models/service_content.py,
схемы в pages/schemas/services.py; карточки и галереи имеют отдельные FK.
У всех секций is_active, у списков position/is_active; сортировка position, pk.
Дочерние элементы имеют FK к секции. Одиночные секции OneToOne к
ServicePageContent; владелец ServicePageContent.page — OneToOne PagesModel(PROTECT).
Никаких произвольных JSON/ReactNode, GenericForeignKey и новых таблиц врачей/акций.

| API key / модель / schema | Поля frontend props → snake_case DTO |
|---|---|
| quadro_section / ServiceQuadro / QuadroSchema | sectionHeader.{title,description,underDescription→under_description,poster,card.{title,description,button}}, cards[].{title,description} |
| title_sticky_section / ServiceSticky / StickySchema | title, cards[].{title,description,theme:white\|green,button}, lastCard→last_card.{poster,button} |
| diagnostic_process_section / ServiceDiagnostics / DiagnosticsSchema | sectionHeader→section_header.{title,description}, cards[].{title,description,poster,hoverElements→button} |
| title_description_sliders / ServiceSlider + ServiceSliderImage / SlidersSchema | sliders[].{key,title,description,textBlock→text_block.{title,description,withButton→with_button},posters[]}; внешний title и textBlock.title — разные поля |
| before_after_section / ServiceBeforeAfter + ServiceBeforeAfterPair / BeforeAfterSchema | descriptionCard→description_card.{title,description}, beforeAfterCard→before_after_card.{beforeLabel→before_label,afterLabel→after_label,initialPosition→initial_position:0..100,pairs[].{beforePoster→before_poster,afterPoster→after_poster,beforeAlt→before_alt,afterAlt→after_alt}} |
| doctors_section / ServiceDoctors / DoctorsSchema | title, button; employees и isSlider остаются frontend/API doctors |
| appointment_section / ServiceAppointment / AppointmentSchema | title, description, poster; форма и callbacks остаются frontend |
| certificates_section / ServiceCertificates + ServiceCertificate / CertificatesSchema | sectionHeader→section_header.{title,card.{title,button}}, certificateCards→certificate_cards[] |
| implant_table_section / ServiceImplants + ServiceImplant / ImplantsSchema | section_header.{title,description}, implants[].{name,manufacturer,guarantee,rate_of_engraftment,immediate_implantation,bone_grafting,aesthetics,option_full_prosthetic_restoration,unique_features} |
| hero_section / ServiceHero / HeroSchema | title,description,poster,button; alternativePicture строится frontend из poster desktop/mobile |
| child_what_includes_section / ServiceChildIncludes + ServiceChildCard / ChildIncludesSchema | section_header.{title,description},cards[].{title,description,poster,card_type:default\|vertical-alexik\|horizontal-alexik} |
| recommends_for_children_section / ServiceRecommendations + ServiceRecommendation / RecommendationsSchema | section_header.{title,description,mockup},cards[].{title,description}; mockup хранится ImageField, DTO PictureFormatSchema, frontend берёт URL для текущего string prop |
| first_visit_section / ServiceFirstVisit + ServiceFirstVisitCard / FirstVisitSchema | section_header.{title,mockup,button},cards[].{title,description,poster,overlay}; mockup ImageField как выше |
| info_tabs_section / ServiceInfoTabs + ServiceInfoTab / InfoTabsSchema | header title,description,additional_tabs_title; tabs[].{key,label,icon,sticky_title,diagnostics,what_includes,eliners}; содержимое описано ниже |
| treatment_tabs_section / ServiceTreatmentTabs + ServiceTreatmentTab / TreatmentTabsSchema | header title,description,additional_tabs_title,left_mockup,right_mockup; tabs[].{key,label,icon,how_it_works,steps,recommendations} |
| вложенный how_it_works / ServiceHowItWorks + ServiceChip / HowItWorksSchema | section_title,left_label,right_label,description,chips[]; компонент не имеет галереи или карточек вопреки общему описанию плана |
| вложенный steps / ServiceSteps + ServiceStep / StepsSchema | title,steps[].{title,button,mockup},is_triple_factoids:boolean |

### Разрешённый вложенный контент

Взрослая ортодонтия: `braces.sticky_title`, `eliners.sticky_title`,
`eliners.eliners` — таблица {section_header,eliners[].{name,country,delivery_time,
steps_time,wearing_comfort,special_cases}}. Таблица не является прейскурантом.
WhatServiceIncludes и StepsForPerfectSmile здесь закомментированы: не переносить.

Взрослое лечение во сне: `narkoz.sticky_title`, `narkoz.diagnostics`,
`sedaciya.what_includes` ({title,cards[].{title,description}}), `sedaciya.diagnostics`.
Детская ортодонтия: brackets/eliners содержат how_it_works.
Детское лечение во сне: sedation содержит how_it_works и steps;
narkoz содержит how_it_works, recommendations и steps.
Вложенные объекты принадлежат конкретной вкладке; совместное владение запрещено.

### Явные решения по расхождениям

- `adult-orthopedics` не использует SECOND slider: ключи first/third/fourth/fifth.
- В adult-consultation THIRD отображается перед SECOND. Ключ не вычисляется из позиции.
- `sedaciya` у взрослых и `sedation` у детей сохраняются как есть.
- Импорт CertificatesSection и константы в adult-hygiene не используются в JSX:
  секция для этой страницы запрещена.
- Hero alternativePicture содержит отдельные изображения прямо в JSX.
  При наполнении использовать эти изображения для poster, ReactNode не сохранять.
- textBlockPosition, isPageHero, disablePosterOverflow, CSS, refs, анимации,
  Alexik3D и состояние вкладок остаются в frontend layout.
- Строковые заголовки остаются CharField, rich text CKEditor5(blog_content).
  Типографика не является HTML sanitizer: новому контенту потребуется проверка
  опасных тегов/атрибутов и URL до публикации и в формах.
- Кнопка нового DTO: title, action(link/appointment/feedback/consultation/dms),
  href для link, target(_self/_blank). Только одно действие; никаких callbacks.
  Маппер восстановит текущие SiteButtonProps. Legacy SiteButtonSchema не менять.

## HTTP и публикация

Целевой GET `/api/v1/pages-content/{branch}/{page}`: schema_version=1,
branch, page и опциональные typed секции в snake_case. Неизвестный маршрут,
отсутствие записи, черновик — 404 без записи в БД. Опубликованный контент — 200.
Для публикации нужен активный первый экран с заголовком и desktop poster;
другие секции необязательны, но заполненные активные объекты должны быть валидны.
Пустой CKEditor HTML не считается текстом. Неполные пары фотографий запрещены.
Картинки через build_picture_format: original/webp/avif, каждый src/mobile;
пока вариантов нет — доступен original. Иконки вкладок — FileField с валидатором.

Скрытые/пустые секции и элементы отсутствуют; false/0 сохраняются.
Технические key/action/theme/branch/page исключить из типографики.
Коллекции получать Prefetch(to_attr), не вызывать filter/order_by в resolver
после prefetch; число запросов не должно зависеть от количества карточек.

Legacy `/landyshevaya/main` и `/{branch}/{page}/meta` неизменны.
Doctors/promotions загружаются отдельно с relation_slug. Все CostOfServices,
OrthoPriceCards и вложенные costs остаются статическими во frontend.

При интеграции: 404 может означать временный fallback на всю статическую страницу.
У опубликованного 200 отсутствие секции намеренно: не подмешивать static секции.
5xx/сеть должны пробрасываться, чтобы ISR сохранял последнюю успешную страницу.

## Миграционный путь и редактирование

Добавлять новые таблицы и миграции после pages/0013. Не менять singleton SEO,
PagesModel, Doctor.pages и Promotion.pages. Существующие данные не переносить.
Инициализация отдельной транзакционной командой по явным slug/name: dry-run,
идемпотентность, только черновики, конфликты сообщать. Реальные тексты/фото
переносятся отдельным этапом. Для редактора достаточно инструкции заполнения;
импорт произвольных URL не требуется.

Unfold: страница контента с разрешёнными по реестру секциями; вложенные списки
глубже поддерживаемого уровня — отдельные Admin со ссылкой/фильтром родителя.
Проверять permissions и родителя на сервере. Публикацию выполнять после
сохранения и проверки всех секций в одной транзакции; флаг публикации не должен
обходить проверку первого экрана. Отдельная ссылка на прежнюю SEO-админку.

## Работа с пилотом adult-therapy

Миграции: `pages/0014` создаёт только новые таблицы и связи; `0015` добавляет
валидаторы отображаемого текста. Старые миграции и данные не изменяются.
Команды выполнять в dev web-контейнере:

```bash
docker-compose -f docker/dev/docker-compose.yml exec web python manage.py migrate
docker-compose -f docker/dev/docker-compose.yml exec web python manage.py init_service_pages --dry-run
docker-compose -f docker/dev/docker-compose.yml exec web python manage.py init_service_pages
```

Инициализация создаёт только отсутствующие записи по явным slug и названиям
соответствующих SEO-моделей, не перезаписывает существующие имена или связи.
Конфликт уникального имени с другим slug откатывает всю команду.
Это не импорт медицинских текстов или изображений.

1. В «Контент → Контент страниц услуг» открыть взрослую терапию.
2. Добавить Quadro: заголовок, desktop poster (обязателен для публикации),
   mobile poster при необходимости, описание, CTA и карточки. Сохранить.
3. Добавить нужные показания, диагностику, заголовок врачей, запись и пары
   до/после. Для пары обязательны обе фотографии; подписи и alt опциональны.
   Учитывать права на клинические фотографии и согласие пациентов.
4. Добавить слайдеры с ключами first, second, third. Внешний title/description
   относятся к заголовку секции; text_title/text_description — к текстовому блоку.
   Сохранить страницу, открыть «Редактировать галерею» у каждого слайдера,
   добавить изображения и позиции. Скрытые/пустые слайдеры не возвращаются.
5. Кнопки: заполнить текст и одно действие. Для link обязательна безопасная
   ссылка (http/https, относительная, якорь, tel/mailto); для остальных действий
   ссылку оставить пустой. _blank/_self используется только для link.
6. В списке выбрать страницу и действие «Опубликовать после проверки».
   Без активного первого экрана с заголовком и изображением публикация отклоняется.
   Чтобы удалить или отключить первый экран, сначала снять страницу с публикации.
7. Проверить GET `/api/v1/pages-content/landyshevaya/adult-therapy`.
   Изображения могут пока содержать только original: варианты добавит Celery.

В пилоте все семь секций опциональны кроме первого экрана при публикации.
Секции без контента, выключенные карточки и пустой CKEditor HTML не попадают в API.
Не загружать реальные медицинские тексты через миграции: наполнение выполняет редактор.
Остальные 14 услуг в реестре остаются черновиками: публикация пока запрещена,
content API возвращает 404; их прежнее SEO независимо работает.

Минимальный пример ответа (изображение — условный путь загруженного файла):

```json
{
  "schema_version": 1,
  "branch": "landyshevaya",
  "page": "adult-therapy",
  "quadro_section": {
    "section_header": {
      "title": "Заголовок из CMS",
      "poster": {"original": {"src": "/media/pages/services/upload.jpg"}}
    }
  }
}
```

Проверки: `make dev-check`, `make dev-test-app APP=pages`, `make dev-test`;
проверка миграций: `manage.py makemigrations --check --dry-run` в web.

Проверенный объём текущей реализации: этап A и пилот этапа B. Отступлений
от выбранной архитектуры нет; C/D и полноценная документация всех будущих
response schemas остаются следующими этапами. Новый публичный ответ пока
реализован только для adult-therapy. Записи других услуг сами по себе не публикуются.

## Исправления ревью

Новые DTO нормализуются независимо от legacy главной. Пустые section_header
диагностики и description_card до/после — optional; обязательные key, фотографии
пары и action/title кнопки сохраняются. Пустой HTML-текст кнопки запрещён.
Slug зарегистрированной услуги защищён моделью и readonly в PagesAdmin;
имя остаётся редактируемым. QuerySet.update/bulk_update не использовать для slug.
ImageVariantsMixin ставит задачи только через on_commit на alias сохранения;
rollback не создаёт задач, ошибка брокера логируется внутри callback.

P3 отложен: text-only save пока повторяет enqueue. Оптимизация должна учитывать
замену файла с тем же именем и идемпотентный конвертер, а также rollback.
Для отсутствующих вариантов повторно сохранить модель либо вызвать
`generate_image_variants_task.delay(app_label, model_name, pk, field_name)`
в Django shell; существующий recovery path сохранён. Старые файлы не удаляются.
