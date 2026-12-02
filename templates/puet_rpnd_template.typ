// Шаблон РПНД ПУЕТ для Pandoc → Typst (CurInSync).
// Це pandoc-шаблон: змінні у знаках долара підставляються з YAML frontmatter syllabus.md
// та program_passport.yaml (передається через --metadata-file у build_pdf.sh).
// Змінювати оформлення — лише за погодженням із Центром забезпечення якості освіти.

// Визначення, на які спирається вихід pandoc (сумісно з pandoc 3.1–3.6).
#let blockquote(body) = [
  #set text(size: 0.92em)
  #block(inset: (left: 1.5em, top: 0.2em, bottom: 0.2em))[#body]
]
#let horizontalrule = line(start: (25%, 0%), end: (75%, 0%))
#let endnote(num, contents) = [
  #stack(dir: ltr, spacing: 3pt, super[#num], contents)
]

#let puet-blue = rgb("#1f3a68")

#set document(title: "$title$")
#set page(
  paper: "a4",
  margin: (top: 2cm, bottom: 2cm, left: 3cm, right: 1.5cm),
  numbering: "1",
  number-align: center,
)
#set text(font: ("Times New Roman", "Liberation Serif", "DejaVu Serif"), size: 12pt, lang: "uk")
#set par(justify: true, leading: 0.65em, first-line-indent: 1.25cm)
#set heading(numbering: none)
#show heading.where(level: 1): it => align(center, text(size: 14pt, weight: "bold", upper(it.body)))
#show heading.where(level: 2): it => block(above: 1.2em, below: 0.6em, text(size: 13pt, weight: "bold", it.body))
#show heading.where(level: 3): it => block(above: 1em, below: 0.5em, text(size: 12pt, weight: "bold", it.body))
#show heading.where(level: 4): it => block(above: 0.9em, below: 0.4em, text(size: 12pt, weight: "bold", style: "italic", it.body))
#show table: set text(size: 10.5pt)
#show table: set par(justify: false, first-line-indent: 0pt)
#set table(stroke: 0.5pt + black, inset: 4pt)
#show terms: it => {
  it.children
    .map(child => [
      #strong[#child.term]
      #block(inset: (left: 1.5em, top: -0.4em))[#child.description]
      ])
    .join()
}

// ------------------------------------------------------------------ титульна сторінка
#page(numbering: none)[
  #set par(first-line-indent: 0pt, justify: false)
  #align(center)[
    #text(weight: "bold")[$if(program.institution)$$program.institution$$else$ПОЛТАВСЬКИЙ УНІВЕРСИТЕТ ЕКОНОМІКИ І ТОРГІВЛІ$endif$] \
    $if(department)$$department$$else$Циклова комісія із загальноосвітніх дисциплін та інформаційних технологій$endif$
  ]
  #v(1.5cm)
  #grid(columns: (1fr, 1fr),
    [],
    [
      *ЗАТВЕРДЖУЮ* \
      Заступник директора з навчальної роботи \
      \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_ \
      «\_\_\_\_» \_\_\_\_\_\_\_\_\_\_\_\_ $if(approval_year)$$approval_year$$else$20\_\_$endif$ р.
    ],
  )
  #v(3cm)
  #align(center)[
    #text(size: 16pt, weight: "bold")[$if(doc_kind)$$doc_kind$$else$РОБОЧА ПРОГРАМА$endif$] \
    #text(size: 13pt)[$if(doc_subtitle)$$doc_subtitle$$else$навчальної дисципліни$endif$] \
    #v(0.4cm)
    #text(size: 18pt, weight: "bold", fill: puet-blue)[«$title$»] \
    #v(0.4cm)
    $if(course_id)$($course_id$$if(elective)$, вибіркова$else$, обов’язкова$endif$)$endif$
  ]
  #v(1.5cm)
  #table(columns: (auto, 1fr), stroke: none, inset: 3pt,
    [Освітньо-професійний ступінь:], [$degree_level$],
    [Галузь знань:], [$if(program.field_of_knowledge)$$program.field_of_knowledge.code$ «$program.field_of_knowledge.title$»$endif$],
    [Спеціальність:], [$specialty$],
    [Освітня програма:], [$if(program.title)$«$program.title$»$endif$],
    [Навчальний рік:], [$academic_year$],
  )
  #v(1fr)
  #align(center)[Полтава – $if(program.year)$$program.year$$endif$]
]

// ------------------------------------------------------------------ опис навчальної дисципліни
$if(course_id)$
#page[
  #set par(first-line-indent: 0pt)
  $if(authors)$
  *Укладачі:* $for(authors)$$authors$$sep$, $endfor$.
  $endif$

  #v(0.5cm)
  #align(center, text(weight: "bold")[ОПИС НАВЧАЛЬНОЇ ДИСЦИПЛІНИ])
  #v(0.2cm)
  #table(columns: (1fr, 1.2fr),
    [Код освітнього компонента], [$course_id$],
    [Кількість кредитів ЄКТС], [$credits_ects$],
    [Загальна кількість годин], [$hours.total$],
    [Лекції, год], [$if(hours.lectures)$$hours.lectures$$else$—$endif$],
    [Практичні / лабораторні, год], [$if(hours.labs)$$hours.labs$$else$—$endif$],
    [Самостійна робота, год], [$if(hours.self_study)$$hours.self_study$$else$—$endif$],
    [Семестр], [$if(semester)$$for(semester)$$semester$$sep$, $endfor$$else$—$endif$],
    [Форма підсумкового контролю], [$if(control_form)$$control_form$$else$—$endif$],
    [Пререквізити], [$if(prerequisites)$$for(prerequisites)$$prerequisites$$sep$, $endfor$$else$—$endif$],
    [Кореквізити], [$if(corequisites)$$for(corequisites)$$corequisites$$sep$, $endfor$$else$—$endif$],
  )
  $if(program_learning_outcomes)$
  #v(0.4cm)
  *Програмні результати навчання:*
  $for(program_learning_outcomes)$
  #block(inset: (left: 0.8em), above: 0.4em)[• *$program_learning_outcomes.code$.* $program_learning_outcomes.description$]
  $endfor$
  $endif$
  $if(tech_stack)$
  #v(0.4cm)
  *Технологічний профіль дисципліни:*
  #table(columns: (auto, auto, 1fr),
    [*Інструмент*], [*Версія*], [*Роль у курсі*],
    $for(tech_stack)$
    [$tech_stack.name$], [$if(tech_stack.version)$$tech_stack.version$$else$—$endif$], [$tech_stack.role$],
    $endfor$
  )
  $endif$
  #v(1fr)
  #text(size: 9pt, fill: gray)[Документ згенеровано автоматично системою CurInSync з репозиторію освітньої програми. $if(git_commit)$Ревізія: $git_commit$.$endif$ $if(last_synced_with_industry)$Остання перевірка актуальності: $last_synced_with_industry$.$endif$]
]
$endif$

$body$
