# LaTeX snippets that were proven on another project

Each of these ran in production on a course manual (lualatex, MiKTeX 26.5,
luamml 0.9.2, December 2026). None has been tried on a dissertation. Before
using one: build without it, confirm the defect it fixes actually occurs in
this document, add it through the ledger, and measure that the page did not
change. Each is a ledger entry with a plain-language reason.

## The tagging line (not a source edit: goes on the command line)

    \DocumentMetadata{lang=en-US,pdfstandard=ua-2,pdfversion=2.0,tagging=on,tagging-setup={math/mathml/luamml=true}}\RequirePackage{lua-unicode-math}

`\RequirePackage{lua-unicode-math}` replaces the math fonts. Leave it off
unless the faculty lead approved that; see `tagging-lessons.md`.

Invocation, one pass (run the document's full pass sequence, at least three
engine passes):

    lualatex -interaction=batchmode -file-line-error -halt-on-error -jobname=main -output-directory=BUILD "\DocumentMetadata{...}\input{main.tex}"

## Title, language, and the viewer's title bar

    \hypersetup{
      pdftitle={The Title Exactly As On The Title Page},
      pdfauthor={Author Name},
      pdflang={en-US},
      pdfdisplaydoctitle=true,
    }

Only if hyperref is already loaded. `lang=` in `\DocumentMetadata` also sets
the language. Check the built PDF's metadata; do not trust the source.

## 1. `alt` key fallback, so one source builds tagged and untagged

`alt={...}` on `\includegraphics` and `tikzpicture` is defined by the tagging
code. Without `\DocumentMetadata` the key does not exist and every figure is a
hard error. If the student must still be able to compile the old way, this
no-op makes the key harmless there and leaves the real one alone when tagging
is on:

    \AtBeginDocument{%
      \makeatletter
      \@ifundefined{KV@Gin@alt}{\define@key{Gin}{alt}{}}{}%
      \@ifpackageloaded{tikz}{%
        \pgfkeysifdefined{/tikz/alt/.@cmd}{}{\tikzset{alt/.code={}}}%
      }{}%
      \@ifundefined{tagpdfsetup}{\newcommand{\tagpdfsetup}[1]{}}{}%
      \makeatother
    }

The last line does the same for `\tagpdfsetup`, used for table headers below.

## Table header rows

Immediately before a table whose first row is the column headings:

    \tagpdfsetup{table/header-rows={1}}

Two heading rows: `{1,2}`. The setting persists; set it again (or to `{}`)
before the next table. Check in the tag tree that the cells became `TH`.
Header columns and merged cells: read the current `latex-lab-table`
documentation (`texdoc latex-lab-table`) for what the installed release
supports.

## 2. luamml writes decimals as three tokens

luamml 0.9.2 lists `.` as an operator, so `0.50` reaches MathML as
`<mn>0</mn><mo>.</mo><mn>50</mn>` and is read "zero dot fifty". This loads
luamml's converter with that one entry removed, before luamml asks for it.
LuaTeX only. Check the log for the Info line; if the converter's source
changed in a later release the patch skips itself and warns.

    \directlua{
      do
        if package.loaded['luamml-convert'] then
          texio.write_nl('Warning: luamml-convert already loaded; decimal MathML fix skipped')
        else
          local path = kpse.find_file('luamml-convert.lua', 'lua')
          local f = path and io.open(path, 'rb')
          if not f then
            texio.write_nl('Warning: luamml-convert.lua not found; decimal MathML fix skipped')
          else
            local src = f:read('a')
            f:close()
            local needle = '["."] = true, '
            local a, b = string.find(src, needle, 1, true)
            if not a then
              texio.write_nl('Warning: luamml-convert.lua always_mo line not as expected; decimal MathML fix skipped')
            else
              src = string.sub(src, 1, a - 1) .. string.sub(src, b + 1)
              local chunk, err = load(src, '=' .. path)
              if not chunk then
                texio.write_nl('Warning: patched luamml-convert.lua did not load: ' .. tostring(err))
              else
                package.loaded['luamml-convert'] = chunk('luamml-convert')
                texio.write_nl('Info: luamml-convert.lua loaded with "." removed from always_mo (decimals as one mn)')
              end
            end
          end
        end
      end
    }

## 3. `\boxed` reaches MathML as replacement characters

amsmath's `\boxed` sets its math inside an `\fbox`, which luamml can only read
as text. This converts the inner math on its own and wraps it as
`<menclose notation="box">`. It redefines `\boxed`; the printed result was
identical on the source project, but measure it here.

    \ExplSyntaxOn
    \AddToHook{package/luamml/after}{
      \RenewDocumentCommand \boxed { m } {
        \luamml_annotate:en {
          nucleus = true,
          mathml = { [0] = 'menclose', notation = 'box', consume_label('a11yboxed') },
        } {
          \fbox {
            \m@th
            \tl_set:Nn \l__luamml_label_tl { a11yboxed }
            \int_set:Nn \l__luamml_flag_int { 17 + 32 * \displaystyle }
            $ \displaystyle #1 $
          }
        }
      }
    }
    \ExplSyntaxOff

## Known source patterns that break tagging

| Pattern | What happens | Repair |
|---|---|---|
| `titlesec` loaded | Dies at the first heading with tagging on | A decision for the faculty lead: it cannot be removed invisibly |
| A float begun right after `\]` with no blank line | "number of automatic begin/end text-unit para hooks differ" | A blank line; confirm the page is unchanged |
| `\section*` and friends inside a list `\item` | Every later item becomes a child of that item | Structural markup, not rewording |
| `\[ ... \]` around a picture | The picture is tagged as a formula | Report; moving it out may change spacing |
| A subscripted `\vec` in display math | Arrow precedes its base in the text layer (MathML is correct) | None known; report |
| One engine pass | Tagged PDF with no MathML, silently | At least three passes; delete stale `*-luamml-mathml.html` first |
