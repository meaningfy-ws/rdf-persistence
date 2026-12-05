## MODIFIED Requirements

### Requirement: The stream gives every match

The Catalogue SHALL stream the summaries of every aggregate a listing matches, with the listing's
filters, sort and access, in the listing's order, paging the store internally, and SHALL stop
reading when the client goes away. A store failure before the first line SHALL be answered with
the problem response a listing gives (503 when the tenant's database is gone); a store failure
after the first line SHALL abort the connection, with no error line, so that a client never takes
a cut stream for a whole one. The
stream SHALL hold the same summaries, in the same order, as
the pages of a cursor walk of the same listing over an unchanged tenant. Each summary SHALL be
one line: the characters U+2028 and U+2029 SHALL be written as JSON escapes, so that a reader
splitting on any line terminator reads the same lines.

#### Scenario: the stream equals the cursor pages
- **GIVEN** 450 books, 300 of genre fiction
- **WHEN** a client streams the books with `genre=fiction&sort=label`, and walks the same listing
  by cursor with `limit=200`
- **THEN** the stream holds the 300 fiction summaries, equal to the concatenation of the three
  pages, in the same order

#### Scenario: nothing matches
- **WHEN** a client streams the books with `genre=poetry` and no book is of that genre
- **THEN** the stream holds no summary

#### Scenario: the store fails mid-stream
- **GIVEN** 450 books, and a store that fails after the first internal page
- **WHEN** a client streams the books
- **THEN** the connection is aborted after the lines already sent, and no line reports an error

#### Scenario: a label holds a line separator
- **GIVEN** a book whose label holds the character U+2028
- **WHEN** a client streams the books
- **THEN** the stream holds one line per book, the character written as its JSON escape (a backslash, `u` and the four hex digits), not raw
- **AND** the book's line parses to its label with the character
