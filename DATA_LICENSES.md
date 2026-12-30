# Data sources and licences

All fetched on 2026-12-31 with anonymous `git clone`.

| Source | What we used | Licence | In this repo |
|---|---|---|---|
| https://github.com/scverse/cookiecutter-scverse at v0.8.0 (`6518dfa1abde`) | The template and its history | BSD-3-Clause | Lines of the template, filled in with neutral answers |
| https://github.com/scverse/ecosystem-packages (`ac8c7ddd2eff`) | `template-repos.yml`, the list of projects | BSD-3-Clause | Project names |
| The 199 listed projects on GitHub | `.cruft.json` and the files that the template manages, with their history | Each project's own | No text. Each line is replaced by a number |

## The template's licence notice

> BSD 3-Clause License
>
> Copyright (c) 2022, scverse®
> All rights reserved.
>
> Redistribution and use in source and binary forms, with or without
> modification, are permitted provided that the following conditions are met:
>
> 1. Redistributions of source code must retain the above copyright notice, this
>    list of conditions and the following disclaimer.
>
> 2. Redistributions in binary form must reproduce the above copyright notice,
>    this list of conditions and the following disclaimer in the documentation
>    and/or other materials provided with the distribution.
>
> 3. Neither the name of the copyright holder nor the names of its
>    contributors may be used to endorse or promote products derived from
>    this software without specific prior written permission.
>
> THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
> AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
> IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
> DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
> FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
> DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
> SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
> CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
> OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
> OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

## Notes

- `src/templatedrift/demo_data.json.gz` (125 KB) is what the demo reads. A line keeps its text only if the template itself makes it from neutral answers.
- Names and email addresses in `.cruft.json` files were used to fill in the template locally. They are not in this repo.
- `bench/results/history.json` lists project names and public commit ids, with counts.
- cruft itself is MIT. No code was copied from it.
