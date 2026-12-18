---
title: Template Compilation (SSTI), Python Object Introspection & XML External Entities
order: 2
read_time_minutes: 16
difficulty: intermediate
authors:
  - Ethical Hacking Dept
---

# Template Compilation (SSTI), Object Introspection & XML Parsers

High-impact server-side injection often arises not from SQL databases, but from **templating engines** and **document/XML parsers** evaluating untrusted user markup.

## 1. Server-Side Template Injection (SSTI) Under the Hood

Template engines (`Jinja2`, `Twig`, `EJS`, `Freemarker`) turn template strings into executable bytecode or AST nodes before formatting data:

```python
# DANGEROUS: User string compiled as template code, NOT passed as template data!
Environment().from_string(user_footer).render(invoice=inv)

# SAFE: Static template on disk receives untrusted value strictly as variable
env.get_template("invoice.html").render(footer_text=user_footer)
```

### Why Blocklisting Template Characters Fails
Developers sometimes attempt input sanitization instead of fixing `from_string()`, blocking `{{`, `}}`, `__class__`, or `import`. Understanding **Jinja2 syntax** and the **Python object model** explains why blocklists collapse:
1. **Alternative Delimiters:** Even when `{{ ... }}` output tags are blocked, Jinja2 **statement blocks (`{% ... %}`)** (`{% print(...) %}` or `{% set x = ... %}`) execute Python expressions natively.
2. **Attribute Introspection Without Underscores (`|attr`):** In Jinja2, filters like `obj|attr('__' ~ 'class' ~ '__')` or built-in template helpers (`lipsum`, `cycler`, `request`) resolve dunder attributes dynamically from ordinary strings without writing literal `__` tokens.
3. **Method Resolution Order (`__mro__`):** Every Python object inherits from `object`. Walking `"". __class__.__mro__[-1].__subclasses__()` (or accessing globals on template utility functions like `lipsum.__globals__`) reaches runtime built-ins (`os`, file I/O) unless execution happens inside an audited sandbox or fixed static templates.

## 2. XML External Entities (XXE) & Parser Capabilities

XML parsers conform to the XML 1.0 specification, which includes **Document Type Definitions (DTD)** capable of defining custom entities (`<!ENTITY>`):

```xml
<!DOCTYPE receipt [
  <!ENTITY ext SYSTEM "file:///app/config.json">
]>
<receipt><note>&ext;</note></receipt>
```

When an XML library (such as `lxml` with `resolve_entities=True`, `libxml2`, or unhardened Java `DocumentBuilderFactory`) resolves DTD external entities:
- **`file://` schemes** read local configuration files, internal credentials, source code, or `/etc/hosts` directly into XML elements.
- **`http://` / `https://` schemes** convert XML upload endpoints into **Server-Side Request Forgery (SSRF)** probes targeting internal VPC hosts and sidecars.
- **Parameter Entities (`%name;`)** allow out-of-band exfiltration even when parsed text is never echoed in the HTTP response.

## 3. Research & Observation Mindset

- **For template features (custom invoices, emails, themes):** Probe benign expressions (`7*7`, `{% print(7*7) %}`, `${7*7}`) and watch for mathematical evaluation vs literal echo. Identify the engine via syntax differences (`Jinja2` vs `Mako` vs `Handlebars`), then search its filter/builtins docs.
- **For XML / SVG / DOCX / SOAP endpoints:** Inspect `Content-Type` (`application/xml`, `image/svg+xml`) and check whether DTD `<!DOCTYPE>` declarations and internal entity expansion (`<!ENTITY test "ok">`) survive parsing.
- **Search keywords:** `"Jinja2 SandboxedEnvironment vs Environment"`, `"Jinja2 attr filter bypass underscores"`, `"Python MRO subclasses introspection"`, `"OWASP XXE Prevention Python lxml defusedxml"`.

## 4. Defensive Engineering Controls

1. **Templates:** Never build templates dynamically from user strings. Store static template files on read-only paths and pass user data strictly as context variables. If user-authored templates are truly required, restrict to logicless templates (e.g., Mustache) or strict `SandboxedEnvironment`.
2. **XML:** Disable DTDs and external entity resolution globally (`defusedxml` in Python, `XMLParser(resolve_entities=False, no_network=True, dtd_validation=False)` in `lxml`), or prefer JSON schemas without DTD support.

## 5. Further Reading & External References

- **Jinja2 Official Security & Sandbox Documentation:** https://jinja.palletsprojects.com/en/stable/sandbox/
- **PortSwigger Web Security Academy — Server-Side Template Injection:** https://portswigger.net/web-security/server-side-template-injection
- **PortSwigger Web Security Academy — XXE Injection:** https://portswigger.net/web-security/xxe
- **OWASP XML External Entity Prevention Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html
- **Python `defusedxml` Security Notes:** https://pypi.org/project/defusedxml/
