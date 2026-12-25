<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  Corpus XML (made by corpus.xsl) to one LaTeX file per application, for XeLaTeX.
  Writes $out/<id>.tex by EXSLT exsl:document.

    xsltproc -stringparam out "$PWD/build/latex/" -o /dev/null latex.xsl build/latex/patents.xml

  Layout after 37 CFR 1.52: letter paper; margins of at least 2.5 cm left and
  2 cm top, right and bottom; 1.5 line spacing; pages numbered at the foot;
  paragraph numbers as printed in specification.pdf; claims from a new page;
  the abstract on a page of its own. Text is set as written: TeX's special
  characters are escaped and TeX ligatures are off, so a double hyphen or backtick stays literal.
-->
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:exsl="http://exslt.org/common"
    xmlns:str="http://exslt.org/strings"
    extension-element-prefixes="exsl str">

  <xsl:output method="text" encoding="UTF-8"/>
  <xsl:strip-space elements="patents application description section claims table row"/>

  <xsl:param name="out" select="'latex/'"/>
  <!-- Fonts, by the name fontconfig knows them. If the main font is not found, TeX Gyre Termes
       is loaded from TeX Live's own files; if the monospace font is not found, DejaVu Sans
       Mono, then Menlo, then Latin Modern Mono (TeX Live's files). -->
  <xsl:param name="mainfont" select="'TeX Gyre Termes'"/>
  <xsl:param name="monofont" select="'DejaVu Sans Mono'"/>

  <xsl:variable name="nl" select="'&#10;'"/>

  <xsl:template match="/patents">
    <xsl:for-each select="application">
      <exsl:document href="{$out}{@id}.tex" method="text" encoding="UTF-8">
        <xsl:apply-templates select="."/>
      </exsl:document>
      <xsl:value-of select="concat(@id, '.tex', $nl)"/>
    </xsl:for-each>
  </xsl:template>

  <xsl:template match="application">
    <xsl:text>% Made by Antecedent (latex.xsl) from the ST.96 XML. Do not edit: edit the specification.
\documentclass[12pt,letterpaper]{article}
\usepackage[letterpaper,top=2.5cm,bottom=2.5cm,left=2.5cm,right=2cm]{geometry}
\usepackage{fontspec}
\IfFontExistsTF{</xsl:text><xsl:value-of select="$mainfont"/><xsl:text>}{\setmainfont{</xsl:text><xsl:value-of select="$mainfont"/><xsl:text>}[Ligatures={TeXOff,NoCommon}]}{%
  \setmainfont{texgyretermes}[Extension=.otf,UprightFont=*-regular,BoldFont=*-bold,
    ItalicFont=*-italic,BoldItalicFont=*-bolditalic,Ligatures={TeXOff,NoCommon}]}
\IfFontExistsTF{</xsl:text><xsl:value-of select="$monofont"/><xsl:text>}{\setmonofont{</xsl:text><xsl:value-of select="$monofont"/><xsl:text>}[Scale=MatchLowercase,Ligatures=TeXOff]}{%
  \IfFontExistsTF{DejaVu Sans Mono}{\setmonofont{DejaVu Sans Mono}[Scale=MatchLowercase,Ligatures=TeXOff]}{%
    \IfFontExistsTF{Menlo}{\setmonofont{Menlo}[Scale=MatchLowercase,Ligatures=TeXOff]}{%
      \setmonofont{lmmono10-regular}[Extension=.otf,Scale=MatchLowercase,Ligatures=TeXOff]}}}
\usepackage{setspace}
\usepackage{fvextra}
\usepackage{longtable,array}
\usepackage{titlesec}
\onehalfspacing
\setlength{\parindent}{0pt}
\setlength{\parskip}{0.5\baselineskip}
\sloppy
\emergencystretch=3em
\hyphenpenalty=10000
\pagestyle{plain}
\titleformat*{\section}{\normalsize\bfseries\filcenter}
\titleformat*{\subsection}{\normalsize\bfseries}
\titleformat*{\subsubsection}{\normalsize\bfseries\itshape}
\titlespacing*{\section}{0pt}{1.2\baselineskip}{0.4\baselineskip}
\titlespacing*{\subsection}{0pt}{0.8\baselineskip}{0.2\baselineskip}
\titlespacing*{\subsubsection}{0pt}{0.6\baselineskip}{0.1\baselineskip}
\fvset{breaklines,breakanywhere,fontsize=\small}
\newcommand{\pnum}[1]{\textbf{[#1]}\quad}
\begin{document}
\begin{center}\textbf{</xsl:text>
    <xsl:call-template name="tex"><xsl:with-param name="s" select="title"/></xsl:call-template>
    <xsl:text>}\end{center}
</xsl:text>
    <xsl:apply-templates select="description/*"/>
    <xsl:apply-templates select="claims"/>
    <xsl:text>
\newpage
\section*{ABSTRACT}
</xsl:text>
    <xsl:call-template name="tex"><xsl:with-param name="s" select="abstract"/></xsl:call-template>
    <xsl:text>
\end{document}
</xsl:text>
  </xsl:template>

  <xsl:template match="section"><xsl:apply-templates/></xsl:template>

  <xsl:template match="heading">
    <xsl:value-of select="$nl"/>
    <xsl:choose>
      <xsl:when test="@level &lt;= 2">\section*{</xsl:when>
      <xsl:when test="@level = 3">\subsection*{</xsl:when>
      <xsl:otherwise>\subsubsection*{</xsl:otherwise>
    </xsl:choose>
    <xsl:call-template name="tex"><xsl:with-param name="s" select="."/></xsl:call-template>
    <xsl:text>}</xsl:text>
    <xsl:value-of select="$nl"/>
  </xsl:template>

  <!-- A code listing: verbatim, its own lines kept; its number, if any, before it -->
  <xsl:template match="p[@kind = 'listing']">
    <xsl:value-of select="$nl"/>
    <xsl:if test="@n"><xsl:value-of select="concat('\pnum{', @n, '}', $nl)"/></xsl:if>
    <xsl:text>\begin{Verbatim}</xsl:text>
    <xsl:value-of select="$nl"/>
    <xsl:value-of select="."/>
    <xsl:value-of select="$nl"/>
    <xsl:text>\end{Verbatim}</xsl:text>
    <xsl:value-of select="$nl"/>
  </xsl:template>

  <xsl:template match="p">
    <xsl:value-of select="$nl"/>
    <xsl:if test="@n"><xsl:value-of select="concat('\pnum{', @n, '}')"/></xsl:if>
    <xsl:for-each select="node()">
      <xsl:choose>
        <xsl:when test="self::table"><xsl:apply-templates select="."/></xsl:when>
        <xsl:otherwise><xsl:call-template name="tex"><xsl:with-param name="s" select="."/></xsl:call-template></xsl:otherwise>
      </xsl:choose>
    </xsl:for-each>
    <xsl:value-of select="concat('\par', $nl)"/>
  </xsl:template>

  <!-- A table: equal ragged-right columns, header rows bold, breaks across pages -->
  <xsl:template match="table">
    <xsl:variable name="cols">
      <xsl:for-each select="row">
        <xsl:sort select="count(cell)" data-type="number" order="descending"/>
        <xsl:if test="position() = 1"><xsl:value-of select="count(cell)"/></xsl:if>
      </xsl:for-each>
    </xsl:variable>
    <xsl:value-of select="concat($nl, '{\small\setstretch{1}', $nl, '\begin{longtable}{|')"/>
    <xsl:call-template name="colspec"><xsl:with-param name="n" select="$cols"/><xsl:with-param name="of" select="$cols"/></xsl:call-template>
    <xsl:value-of select="concat('}\hline', $nl)"/>
    <xsl:for-each select="row">
      <xsl:variable name="head" select="@head = 'true'"/>
      <xsl:for-each select="cell">
        <xsl:if test="position() &gt; 1"> &amp; </xsl:if>
        <xsl:if test="$head">\textbf{</xsl:if>
        <xsl:call-template name="cell"><xsl:with-param name="s" select="normalize-space(.)"/></xsl:call-template>
        <xsl:if test="$head">}</xsl:if>
      </xsl:for-each>
      <xsl:value-of select="concat(' \\ \hline', $nl)"/>
      <xsl:if test="$head and not(following-sibling::row[1][@head = 'true'])"><xsl:value-of select="concat('\endhead', $nl)"/></xsl:if>
    </xsl:for-each>
    <xsl:value-of select="concat('\end{longtable}}', $nl)"/>
  </xsl:template>

  <xsl:template name="colspec">
    <xsl:param name="n"/>
    <xsl:param name="of"/>
    <xsl:if test="$n &gt; 0">
      <xsl:value-of select="concat('&gt;{\raggedright\arraybackslash}p{\dimexpr(\linewidth-', 2 * $of, '\tabcolsep-', $of + 1, '\arrayrulewidth)/', $of, '\relax}|')"/>
      <xsl:call-template name="colspec"><xsl:with-param name="n" select="$n - 1"/><xsl:with-param name="of" select="$of"/></xsl:call-template>
    </xsl:if>
  </xsl:template>

  <!-- Claims from a new page; the steps of a claim each on a line of their own -->
  <xsl:template match="claims">
    <xsl:value-of select="concat($nl, '\newpage', $nl)"/>
    <xsl:if test="@preamble">
      <xsl:call-template name="tex"><xsl:with-param name="s" select="@preamble"/></xsl:call-template>
      <xsl:value-of select="concat('\par', $nl)"/>
    </xsl:if>
    <xsl:for-each select="claim">
      <xsl:value-of select="concat($nl, @n, '.\ ')"/>
      <xsl:variable name="t">
        <xsl:call-template name="tex"><xsl:with-param name="s" select="."/></xsl:call-template>
      </xsl:variable>
      <xsl:value-of select="str:replace(str:replace(string($t), concat($nl, $nl), $nl), $nl, '\newline\hspace*{2em}')"/>
      <xsl:value-of select="concat('\par', $nl)"/>
    </xsl:for-each>
  </xsl:template>

  <!-- A table cell: a line may break after _ or /, and every 10 characters within a
       string of more than 20 without a space (hashes); the characters are unchanged -->
  <xsl:variable name="soft" select="'&#xE001;'"/>
  <xsl:template name="cell">
    <xsl:param name="s"/>
    <xsl:variable name="marked">
      <xsl:for-each select="str:tokenize($s, ' ')">
        <xsl:if test="position() &gt; 1"><xsl:text> </xsl:text></xsl:if>
        <xsl:choose>
          <xsl:when test="string-length(.) &gt; 20">
            <xsl:call-template name="chunk"><xsl:with-param name="s" select="string(.)"/></xsl:call-template>
          </xsl:when>
          <xsl:otherwise>
            <xsl:value-of select="str:replace(str:replace(string(.), '_', concat('_', $soft)), '/', concat('/', $soft))"/>
          </xsl:otherwise>
        </xsl:choose>
      </xsl:for-each>
    </xsl:variable>
    <xsl:variable name="t">
      <xsl:call-template name="tex"><xsl:with-param name="s" select="string($marked)"/></xsl:call-template>
    </xsl:variable>
    <xsl:value-of select="str:replace(string($t), $soft, '\hspace{0pt}')"/>
  </xsl:template>

  <xsl:template name="chunk">
    <xsl:param name="s"/>
    <xsl:choose>
      <xsl:when test="string-length($s) &lt;= 10"><xsl:value-of select="$s"/></xsl:when>
      <xsl:otherwise>
        <xsl:value-of select="concat(substring($s, 1, 10), $soft)"/>
        <xsl:call-template name="chunk"><xsl:with-param name="s" select="substring($s, 11)"/></xsl:call-template>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>

  <!-- Escape TeX's special characters; a backslash is held aside while braces are escaped -->
  <xsl:template name="tex">
    <xsl:param name="s"/>
    <xsl:variable name="b" select="'&#xE000;'"/>
    <xsl:variable name="s1" select="str:replace(str:replace(str:replace(string($s), '\', $b), '{', '\{'), '}', '\}')"/>
    <xsl:variable name="s2" select="str:replace(str:replace(str:replace(str:replace($s1, $b, '\textbackslash{}'), '$', '\$'), '&amp;', '\&amp;'), '#', '\#')"/>
    <xsl:variable name="s3" select="str:replace(str:replace(str:replace(str:replace($s2, '_', '\_'), '%', '\%'), '^', '\^{}'), '~', '\textasciitilde{}')"/>
    <!-- Box-drawing characters (directory trees in prose) are set in the monospace font, which has them -->
    <xsl:value-of select="str:replace(str:replace(str:replace(str:replace(str:replace(str:replace($s3,
        '─', '{\ttfamily ─}'), '│', '{\ttfamily │}'), '├', '{\ttfamily ├}'), '└', '{\ttfamily └}'),
        '┌', '{\ttfamily ┌}'), '┐', '{\ttfamily ┐}')"/>
  </xsl:template>
</xsl:stylesheet>
