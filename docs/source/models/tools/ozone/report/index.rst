tools.ozone.report
==================

Report intake and handling.

.. automodule:: atproto_client.models.tools.ozone.report
   :members:
   :show-inheritance:
   :undoc-members:

.. grid:: 1 2 2 3
   :gutter: 3

   .. grid-item-card:: :octicon:`zap;1em;sd-mr-1` assignModerator
      :link: /models/tools/ozone/report/assignModerator
      :link-type: doc

      Assign a report to a user.

   .. grid-item-card:: :octicon:`zap;1em;sd-mr-1` closeReport
      :link: /models/tools/ozone/report/closeReport
      :link-type: doc

      Close a report as actioned with provided ``actionEventId`` or no-action if it is omitted.

   .. grid-item-card:: :octicon:`zap;1em;sd-mr-1` closeReports
      :link: /models/tools/ozone/report/closeReports
      :link-type: doc

      Close eligible reports on a subject matching the given criteria, optionally linking an existing moderation action.

   .. grid-item-card:: :octicon:`zap;1em;sd-mr-1` createActivity
      :link: /models/tools/ozone/report/createActivity
      :link-type: doc

      Register an activity on a report.

   .. grid-item-card:: :octicon:`code;1em;sd-mr-1` defs
      :link: /models/tools/ozone/report/defs
      :link-type: doc

      Shared type definitions.

   .. grid-item-card:: :octicon:`search;1em;sd-mr-1` getAssignments
      :link: /models/tools/ozone/report/getAssignments
      :link-type: doc

      Get assignments for reports.

   .. grid-item-card:: :octicon:`search;1em;sd-mr-1` getHistoricalStats
      :link: /models/tools/ozone/report/getHistoricalStats
      :link-type: doc

      Get historical daily report statistics.

   .. grid-item-card:: :octicon:`search;1em;sd-mr-1` getLatestReport
      :link: /models/tools/ozone/report/getLatestReport
      :link-type: doc

      Get the most recent report.

   .. grid-item-card:: :octicon:`search;1em;sd-mr-1` getLiveStats
      :link: /models/tools/ozone/report/getLiveStats
      :link-type: doc

      Get live report statistics for the current UTC calendar day.

   .. grid-item-card:: :octicon:`search;1em;sd-mr-1` getReport
      :link: /models/tools/ozone/report/getReport
      :link-type: doc

      Get details about a single moderation report by ID.

   .. grid-item-card:: :octicon:`search;1em;sd-mr-1` getStatGroupDetails
      :link: /models/tools/ozone/report/getStatGroupDetails
      :link-type: doc

      Get additional details for a stat group.

   .. grid-item-card:: :octicon:`search;1em;sd-mr-1` listActivities
      :link: /models/tools/ozone/report/listActivities
      :link-type: doc

      List all activities for a report, sorted most-recent-first.

   .. grid-item-card:: :octicon:`search;1em;sd-mr-1` queryActivities
      :link: /models/tools/ozone/report/queryActivities
      :link-type: doc

      Query report activities across all reports, ordered by createdAt.

   .. grid-item-card:: :octicon:`search;1em;sd-mr-1` queryModeratorActivity
      :link: /models/tools/ozone/report/queryModeratorActivity
      :link-type: doc

      Read authorized moderator events and report activity in one chronological history.

   .. grid-item-card:: :octicon:`search;1em;sd-mr-1` queryReports
      :link: /models/tools/ozone/report/queryReports
      :link-type: doc

      View moderation reports.

   .. grid-item-card:: :octicon:`zap;1em;sd-mr-1` reassignQueue
      :link: /models/tools/ozone/report/reassignQueue
      :link-type: doc

      Manually reassign a report to a different queue (or unassign it).

   .. grid-item-card:: :octicon:`zap;1em;sd-mr-1` refreshStats
      :link: /models/tools/ozone/report/refreshStats
      :link-type: doc

      Recompute report statistics for a date range.

   .. grid-item-card:: :octicon:`zap;1em;sd-mr-1` unassignModerator
      :link: /models/tools/ozone/report/unassignModerator
      :link-type: doc

      Remove report assignment.

.. toctree::
   :hidden:
   :maxdepth: 1

   assignModerator </models/tools/ozone/report/assignModerator>
   closeReport </models/tools/ozone/report/closeReport>
   closeReports </models/tools/ozone/report/closeReports>
   createActivity </models/tools/ozone/report/createActivity>
   defs </models/tools/ozone/report/defs>
   getAssignments </models/tools/ozone/report/getAssignments>
   getHistoricalStats </models/tools/ozone/report/getHistoricalStats>
   getLatestReport </models/tools/ozone/report/getLatestReport>
   getLiveStats </models/tools/ozone/report/getLiveStats>
   getReport </models/tools/ozone/report/getReport>
   getStatGroupDetails </models/tools/ozone/report/getStatGroupDetails>
   listActivities </models/tools/ozone/report/listActivities>
   queryActivities </models/tools/ozone/report/queryActivities>
   queryModeratorActivity </models/tools/ozone/report/queryModeratorActivity>
   queryReports </models/tools/ozone/report/queryReports>
   reassignQueue </models/tools/ozone/report/reassignQueue>
   refreshStats </models/tools/ozone/report/refreshStats>
   unassignModerator </models/tools/ozone/report/unassignModerator>
