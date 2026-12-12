Use `get_facility` for the node layout and `get_resources` for current
availability. Use `get_projects` to identify base project names. For balances,
expiry and filesystem quotas, check `myproject --state <project>` and the
CINES storage documentation. Keep large build trees and intermediate job
files in project Scratch when inode counts are high. Move results you need
to retain to project Work or archive them before Scratch purges.
