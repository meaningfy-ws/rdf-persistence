# #1011 feat: offer a file's content from the layer's detail

Labels: 

**What.** The React layer's `ResourceDetail` shows a file's name and size but no way to open its content.
Offer it: a button that fetches `GET …/content` with the token and opens or downloads it.

**Why.** A plain link cannot carry a bearer token, so every application writes its own content page.

**Done when** the detail of a class with file content offers it, the fetch sends the token, and the object
URL is revoked after use, with a component test.

Refs: react-layer


