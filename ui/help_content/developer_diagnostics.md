### Developer Diagnostics
#### Purpose
Tools for debugging, database maintenance, and system health checks.

#### Metrics
- **Database Size**: Total disk space used by the SQLite database.
- **Index Health**: Performance status of database lookups.
- **Memory Usage**: RAM utilized by the application.

#### Interpretation
If lookups are slow, check 'Index Health' and consider rebuilding indexes.

#### Practical Examples
Use 'Vacuum Database' to reclaim space after deleting large amounts of old data.

#### Business Tips
Regularly check 'Database Size' to ensure you don't run out of disk space during large crawls.

#### Common Mistakes
Running heavy diagnostics during an active crawl, which can slow down both operations.
