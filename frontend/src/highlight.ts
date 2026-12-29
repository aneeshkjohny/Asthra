import hljs from 'highlight.js/lib/core'
import css from 'highlight.js/lib/languages/css'
import javascript from 'highlight.js/lib/languages/javascript'
import xml from 'highlight.js/lib/languages/xml'

hljs.registerLanguage('css', css)
hljs.registerLanguage('javascript', javascript)
hljs.registerLanguage('xml', xml) // also HTML, with the style and script in it

/** Code as HTML with coloured pieces. Whatever is in the code is escaped. */
export const highlight = (code: string, language: 'css' | 'javascript' | 'xml'): string => hljs.highlight(code, { language }).value
