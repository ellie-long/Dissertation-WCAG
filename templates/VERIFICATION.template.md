# How we know nothing else changed, and how you can check it yourself

[If any chapter is not yet done, say so here and list the chapters covered.]

## What you have

| Folder or file | What it is |
|---|---|
| `approved/` | Your dissertation exactly as you gave it to us. Never edited. |
| `[case]-source-accessible.zip` | The same source with the additions. |
| `[case]-accessible.pdf` | The PDF built from it. |
| `CHANGES.md` | Every addition, with the text before and after. |

## What we checked

### 1. The source files
A program took your approved source, applied the [n] changes listed in
`CHANGES.md` one by one, and compared the result with the accessible source,
byte by byte. Result: [identical]. This means a change that is not on the
list cannot be in the files. [n] files differ from your originals: [list].
Every figure file is identical to yours.

### 2. The words in the PDF
Every word of your approved PDF was compared, in order, with every word of
the accessible PDF: [n] words, [0] differences. [State any "look" items and
what they turned out to be.]

### 3. The figures in the PDF
[n] embedded images compared by their pixels: [identical]. [How vector
figures were compared: each page rendered as an image and compared.]

### 4. The pages
Page count: [n] and [n]. [Line and page breaks: identical / these pages
differ, and how: list every one.] [Fonts: same list / what differs.]

### 5. Rebuilding on our machine
[Whether our build of your untouched source matched your PDF exactly. If not:
what differed, and that this difference comes from a different TeX version,
not from the accessibility work.]

## Check it yourself, without any programming

1. Unzip the accessible source next to your `approved/` folder.
2. Install [a free folder-comparison tool; name one per platform].
3. Compare the two folders. [What they will see: n files marked as different,
   everything else identical.]
4. Open each differing file. Every highlighted difference should be an entry
   in `CHANGES.md`. [What an alt-text difference looks like, with a real
   example from this dissertation.]

## Check it yourself, with Python

```
[exact commands: the replay check and the PDF comparison, with real paths]
```

[What a passing result prints.]

## What has not been verified, and how to settle it

| Check | Why we could not do it | How to do it (free) |
|---|---|---|
| PDF/UA validation | [veraPDF not installed here] | [steps] |
| Reading order | [no program can judge it; we walked n pages by hand] | [PAC, or listen with a screen reader] |
| Acrobat accessibility check | [...] | [menu path] |
| Listening with a screen reader | [...] | [see STUDENT-REVIEW.md] |
