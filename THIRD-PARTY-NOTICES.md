# Third-party notices

Asthra uses the packages below when it runs. They come from PyPI and npm when you install Asthra; none is copied into this repository. The lists were generated on 30 December 2026 from what the two lock files install.

No package is under the GPL or AGPL. Some Python packages contain compiled libraries with licences of their own, which the lists do not show:

- **lxml** includes iconv (LGPL 2.1), libxml2 and libxslt (MIT) and zlib.
- **numpy** includes OpenBLAS and LAPACK (BSD) and, on some systems, two libraries of the GCC compiler: libgfortran (GPL 3 with an exception that allows its use in any program) and libquadmath (LGPL 2.1).
- **onnxruntime** includes the libraries that its file `ThirdPartyNotices.txt` lists, such as Eigen (MPL 2.0).
- **pillow** includes image and font libraries, among them FreeType, available under the FreeType License.
- **pypdfium2** includes PDFium and the libraries it is built from.

Their full texts are in each installed package's `*.dist-info/licenses` folder.

## If you distribute built files

A release archive with `frontend/dist`, or a bundle with Python packages, must carry the full licence texts of everything in it: each package's own, all of those in the `licenses` folders of `lxml`, `numpy`, `pillow` and `pypdfium2`, and `ThirdPartyNotices.txt` of `onnxruntime`. For iconv and libquadmath, the LGPL also asks that people can replace that library. These lists are not enough.

## Updating the lists

In a new environment that holds only the locked packages:

```bash
python3 -m venv /tmp/asthra-licences && /tmp/asthra-licences/bin/pip install --require-hashes -r backend/requirements.lock
pipx run pip-licenses==6.0.2 --python=/tmp/asthra-licences/bin/python --format=markdown --with-urls --order=name

cd frontend && npm ci --omit=dev
npx license-checker@25.0.1 --production --excludePrivatePackages --markdown
```

## Python packages

| Name              | Version    | License                                       | URL                                                                                |
|-------------------|------------|-----------------------------------------------|------------------------------------------------------------------------------------|
| PyYAML            | 6.0.5      | MIT; MIT License                              | https://pyyaml.org/                                                                |
| annotated-doc     | 0.0.7      | MIT                                           | https://github.com/fastapi/annotated-doc                                           |
| annotated-types   | 0.9.0      | MIT                                           | https://github.com/annotated-types/annotated-types                                 |
| anyio             | 4.16.0     | MIT                                           | https://anyio.readthedocs.io/en/stable/versionhistory.html                         |
| certifi           | 2026.11.20 | MPL-2.0; Mozilla Public License 2.0 (MPL 2.0) | https://github.com/certifi/python-certifi                                          |
| click             | 8.5.1      | BSD-3-Clause                                  | https://github.com/pallets/click/                                                  |
| defusedxml        | 0.7.1      | PSFL; Python Software Foundation License      | https://github.com/tiran/defusedxml                                                |
| et_xmlfile        | 2.0.0      | MIT; MIT License                              | https://foss.heptapod.net/openpyxl/et_xmlfile                                      |
| fastapi           | 0.169.0    | MIT                                           | https://github.com/fastapi/fastapi                                                 |
| flatbuffers       | 26.12.11   | Apache 2.0                                    | https://google.github.io/flatbuffers/                                              |
| h11               | 0.16.0     | MIT; MIT License                              | https://github.com/python-hyper/h11                                                |
| httpcore          | 1.0.9      | BSD-3-Clause                                  | https://www.encode.io/httpcore/                                                    |
| httptools         | 0.9.0      | MIT                                           | https://github.com/MagicStack/httptools                                            |
| httpx             | 0.29.0     | BSD-3-Clause                                  | https://github.com/encode/httpx                                                    |
| idna              | 3.22       | BSD-3-Clause                                  | https://github.com/kjd/idna                                                        |
| lxml              | 6.2.1      | BSD-3-Clause                                  | https://lxml.de/                                                                   |
| numpy             | 2.4.6      | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | https://numpy.org                                                                  |
| onnxruntime       | 1.32.0     | MIT License                                   | https://onnxruntime.ai                                                             |
| openpyxl          | 3.1.5      | MIT; MIT License                              | https://openpyxl.readthedocs.io                                                    |
| opentelemetry-api | 1.46.2     | Apache-2.0                                    | https://github.com/open-telemetry/opentelemetry-python/tree/main/opentelemetry-api |
| packaging         | 26.4       | Apache-2.0 OR BSD-2-Clause                    | https://github.com/pypa/packaging                                                  |
| pillow            | 13.0.0     | MIT-CMU                                       | https://python-pillow.org                                                          |
| protobuf          | 7.37.1     | BSD-3-Clause                                  | https://developers.google.com/protocol-buffers/                                    |
| pydantic          | 2.14.4     | MIT                                           | https://github.com/pydantic/pydantic                                               |
| pydantic_core     | 2.50.5     | MIT                                           | https://github.com/pydantic                                                        |
| pypdf             | 7.4.2      | BSD-3-Clause                                  | https://github.com/py-pdf/pypdf                                                    |
| pypdfium2         | 5.16.1     | BSD-3-Clause, Apache-2.0, dependency licenses | https://github.com/pypdfium2-team/pypdfium2                                        |
| python-docx       | 1.2.0      | MIT; MIT License                              | https://github.com/python-openxml/python-docx                                      |
| python-dotenv     | 1.2.5      | BSD-3-Clause                                  | https://github.com/theskumar/python-dotenv                                         |
| python-multipart  | 0.0.37     | Apache-2.0                                    | https://github.com/Kludex/python-multipart                                         |
| starlette         | 1.11.2     | BSD-3-Clause                                  | https://github.com/Kludex/starlette                                                |
| typing-inspection | 0.4.5      | MIT                                           | https://github.com/pydantic/typing-inspection                                      |
| typing_extensions | 4.16.0     | PSF-2.0                                       | https://github.com/python/typing_extensions                                        |
| uvicorn           | 0.58.0     | BSD-3-Clause                                  | https://uvicorn.dev/                                                               |
| uvloop            | 0.24.0     | Apache Software License; MIT License          | UNKNOWN                                                                            |
| watchfiles        | 1.3.0      | MIT; MIT License                              | https://github.com/samuelcolvin/watchfiles                                         |
| websockets        | 17.4       | BSD-3-Clause                                  | https://github.com/python-websockets/websockets                                    |

## npm packages in the built UI

- [@types/debug@4.1.13](https://github.com/DefinitelyTyped/DefinitelyTyped) - MIT
- [@types/estree-jsx@1.0.5](https://github.com/DefinitelyTyped/DefinitelyTyped) - MIT
- [@types/estree@1.0.10](https://github.com/DefinitelyTyped/DefinitelyTyped) - MIT
- [@types/hast@3.0.5](https://github.com/DefinitelyTyped/DefinitelyTyped) - MIT
- [@types/mdast@4.0.4](https://github.com/DefinitelyTyped/DefinitelyTyped) - MIT
- [@types/ms@2.1.0](https://github.com/DefinitelyTyped/DefinitelyTyped) - MIT
- [@types/prop-types@15.7.15](https://github.com/DefinitelyTyped/DefinitelyTyped) - MIT
- [@types/react@18.3.31](https://github.com/DefinitelyTyped/DefinitelyTyped) - MIT
- [@types/unist@2.0.11](https://github.com/DefinitelyTyped/DefinitelyTyped) - MIT
- [@types/unist@3.0.3](https://github.com/DefinitelyTyped/DefinitelyTyped) - MIT
- [@ungap/structured-clone@1.4.0](https://github.com/ungap/structured-clone) - ISC
- [bail@2.0.2](https://github.com/wooorm/bail) - MIT
- [ccount@2.0.1](https://github.com/wooorm/ccount) - MIT
- [character-entities-html4@2.1.0](https://github.com/wooorm/character-entities-html4) - MIT
- [character-entities-legacy@3.0.0](https://github.com/wooorm/character-entities-legacy) - MIT
- [character-entities@2.0.2](https://github.com/wooorm/character-entities) - MIT
- [character-reference-invalid@2.0.1](https://github.com/wooorm/character-reference-invalid) - MIT
- [comma-separated-tokens@2.0.3](https://github.com/wooorm/comma-separated-tokens) - MIT
- [csstype@3.2.3](https://github.com/frenic/csstype) - MIT
- [debug@4.4.3](https://github.com/debug-js/debug) - MIT
- [decode-named-character-reference@1.3.0](https://github.com/wooorm/decode-named-character-reference) - MIT
- [dequal@2.0.3](https://github.com/lukeed/dequal) - MIT
- [devlop@1.1.0](https://github.com/wooorm/devlop) - MIT
- [escape-string-regexp@5.0.0](https://github.com/sindresorhus/escape-string-regexp) - MIT
- [estree-util-is-identifier-name@3.0.0](https://github.com/syntax-tree/estree-util-is-identifier-name) - MIT
- [extend@3.0.2](https://github.com/justmoon/node-extend) - MIT
- [hast-util-to-jsx-runtime@2.3.7](https://github.com/syntax-tree/hast-util-to-jsx-runtime) - MIT
- [hast-util-to-text@4.0.3](https://github.com/syntax-tree/hast-util-to-text) - MIT
- [hast-util-whitespace@3.0.0](https://github.com/syntax-tree/hast-util-whitespace) - MIT
- [highlight.js@11.11.2](https://github.com/highlightjs/highlight.js) - BSD-3-Clause
- [highlight.js@11.12.0](https://github.com/highlightjs/highlight.js) - BSD-3-Clause
- [html-url-attributes@3.0.1](https://github.com/rehypejs/rehype-minify/tree/main/packages/html-url-attributes) - MIT
- [inline-style-parser@0.2.9](https://github.com/remarkablemark/inline-style-parser) - MIT
- [is-alphabetical@2.0.1](https://github.com/wooorm/is-alphabetical) - MIT
- [is-alphanumerical@2.0.1](https://github.com/wooorm/is-alphanumerical) - MIT
- [is-decimal@2.0.1](https://github.com/wooorm/is-decimal) - MIT
- [is-hexadecimal@2.0.1](https://github.com/wooorm/is-hexadecimal) - MIT
- [is-plain-obj@4.1.0](https://github.com/sindresorhus/is-plain-obj) - MIT
- [js-tokens@4.0.0](https://github.com/lydell/js-tokens) - MIT
- [longest-streak@3.1.0](https://github.com/wooorm/longest-streak) - MIT
- [loose-envify@1.4.0](https://github.com/zertosh/loose-envify) - MIT
- [lowlight@3.3.0](https://github.com/wooorm/lowlight) - MIT
- [markdown-table@3.1.0](https://github.com/wooorm/markdown-table) - MIT
- [mdast-util-find-and-replace@3.0.4](https://github.com/syntax-tree/mdast-util-find-and-replace) - MIT
- [mdast-util-from-markdown@2.1.0](https://github.com/syntax-tree/mdast-util-from-markdown) - MIT
- [mdast-util-gfm-autolink-literal@2.0.1](https://github.com/syntax-tree/mdast-util-gfm-autolink-literal) - MIT
- [mdast-util-gfm-footnote@2.1.0](https://github.com/syntax-tree/mdast-util-gfm-footnote) - MIT
- [mdast-util-gfm-strikethrough@2.0.1](https://github.com/syntax-tree/mdast-util-gfm-strikethrough) - MIT
- [mdast-util-gfm-table@2.0.1](https://github.com/syntax-tree/mdast-util-gfm-table) - MIT
- [mdast-util-gfm-task-list-item@2.0.0](https://github.com/syntax-tree/mdast-util-gfm-task-list-item) - MIT
- [mdast-util-gfm@3.1.0](https://github.com/syntax-tree/mdast-util-gfm) - MIT
- [mdast-util-mdx-expression@2.0.1](https://github.com/syntax-tree/mdast-util-mdx-expression) - MIT
- [mdast-util-mdx-jsx@3.2.1](https://github.com/syntax-tree/mdast-util-mdx-jsx) - MIT
- [mdast-util-mdxjs-esm@2.0.1](https://github.com/syntax-tree/mdast-util-mdxjs-esm) - MIT
- [mdast-util-phrasing@4.1.0](https://github.com/syntax-tree/mdast-util-phrasing) - MIT
- [mdast-util-to-hast@13.2.1](https://github.com/syntax-tree/mdast-util-to-hast) - MIT
- [mdast-util-to-markdown@2.2.2](https://github.com/syntax-tree/mdast-util-to-markdown) - MIT
- [mdast-util-to-string@4.0.0](https://github.com/syntax-tree/mdast-util-to-string) - MIT
- [micromark-core-commonmark@2.0.4](https://github.com/micromark/micromark/tree/main/packages/micromark-core-commonmark) - MIT
- [micromark-extension-gfm-autolink-literal@2.1.0](https://github.com/micromark/micromark-extension-gfm-autolink-literal) - MIT
- [micromark-extension-gfm-footnote@2.1.0](https://github.com/micromark/micromark-extension-gfm-footnote) - MIT
- [micromark-extension-gfm-strikethrough@2.1.0](https://github.com/micromark/micromark-extension-gfm-strikethrough) - MIT
- [micromark-extension-gfm-table@2.1.2](https://github.com/micromark/micromark-extension-gfm-table) - MIT
- [micromark-extension-gfm-tagfilter@2.0.0](https://github.com/micromark/micromark-extension-gfm-tagfilter) - MIT
- [micromark-extension-gfm-task-list-item@2.1.0](https://github.com/micromark/micromark-extension-gfm-task-list-item) - MIT
- [micromark-extension-gfm@3.0.0](https://github.com/micromark/micromark-extension-gfm) - MIT
- [micromark-factory-destination@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-factory-destination) - MIT
- [micromark-factory-label@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-factory-label) - MIT
- [micromark-factory-space@2.1.0](https://github.com/micromark/micromark/tree/main/packages/micromark-factory-space) - MIT
- [micromark-factory-title@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-factory-title) - MIT
- [micromark-factory-whitespace@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-factory-whitespace) - MIT
- [micromark-util-character@2.1.1](https://github.com/micromark/micromark/tree/main/packages/micromark-util-character) - MIT
- [micromark-util-chunked@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-util-chunked) - MIT
- [micromark-util-classify-character@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-util-classify-character) - MIT
- [micromark-util-combine-extensions@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-util-combine-extensions) - MIT
- [micromark-util-decode-numeric-character-reference@2.0.2](https://github.com/micromark/micromark/tree/main/packages/micromark-util-decode-numeric-character-reference) - MIT
- [micromark-util-decode-string@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-util-decode-string) - MIT
- [micromark-util-edit-map@1.0.0](https://github.com/micromark/micromark/tree/main/packages/micromark-util-edit-map) - MIT
- [micromark-util-encode@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-util-encode) - MIT
- [micromark-util-html-tag-name@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-util-html-tag-name) - MIT
- [micromark-util-normalize-identifier@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-util-normalize-identifier) - MIT
- [micromark-util-resolve-all@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-util-resolve-all) - MIT
- [micromark-util-sanitize-uri@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-util-sanitize-uri) - MIT
- [micromark-util-subtokenize@2.1.0](https://github.com/micromark/micromark/tree/main/packages/micromark-util-subtokenize) - MIT
- [micromark-util-symbol@2.0.1](https://github.com/micromark/micromark/tree/main/packages/micromark-util-symbol) - MIT
- [micromark-util-types@2.0.3](https://github.com/micromark/micromark/tree/main/packages/micromark-util-types) - MIT
- [micromark@4.0.3](https://github.com/micromark/micromark/tree/main/packages/micromark) - MIT
- [ms@2.1.3](https://github.com/vercel/ms) - MIT
- [parse-entities@4.0.2](https://github.com/wooorm/parse-entities) - MIT
- [property-information@7.2.0](https://github.com/wooorm/property-information) - MIT
- [react-dom@18.3.1](https://github.com/facebook/react) - MIT
- [react-markdown@9.1.0](https://github.com/remarkjs/react-markdown) - MIT
- [react@18.3.1](https://github.com/facebook/react) - MIT
- [rehype-highlight@7.0.2](https://github.com/rehypejs/rehype-highlight) - MIT
- [remark-gfm@4.0.1](https://github.com/remarkjs/remark-gfm) - MIT
- [remark-parse@11.0.0](https://github.com/remarkjs/remark/tree/main/packages/remark-parse) - MIT
- [remark-rehype@11.1.2](https://github.com/remarkjs/remark-rehype) - MIT
- [remark-stringify@11.0.0](https://github.com/remarkjs/remark/tree/main/packages/remark-stringify) - MIT
- [scheduler@0.23.2](https://github.com/facebook/react) - MIT
- [space-separated-tokens@2.0.2](https://github.com/wooorm/space-separated-tokens) - MIT
- [stringify-entities@4.0.4](https://github.com/wooorm/stringify-entities) - MIT
- [style-to-object@2.0.2](https://github.com/remarkablemark/style-to-object) - MIT
- [trim-lines@3.0.1](https://github.com/wooorm/trim-lines) - MIT
- [trough@2.2.0](https://github.com/wooorm/trough) - MIT
- [unified@11.0.5](https://github.com/unifiedjs/unified) - MIT
- [unist-util-is@6.0.1](https://github.com/syntax-tree/unist-util-is) - MIT
- [unist-util-position@5.0.0](https://github.com/syntax-tree/unist-util-position) - MIT
- [unist-util-stringify-position@4.0.0](https://github.com/syntax-tree/unist-util-stringify-position) - MIT
- [unist-util-visit-parents@6.1.0](https://github.com/syntax-tree/unist-util-visit-parents) - MIT
- [unist-util-visit@5.2.0](https://github.com/syntax-tree/unist-util-visit) - MIT
- [vfile-message@4.0.3](https://github.com/vfile/vfile-message) - MIT
- [vfile@6.0.3](https://github.com/vfile/vfile) - MIT
- [zwitch@2.0.4](https://github.com/wooorm/zwitch) - MIT
