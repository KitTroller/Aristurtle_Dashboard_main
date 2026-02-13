This file describes the rosbag management pipeline that the user wants you to implement. The pipeline's main priority is the user's experience when using the website, while the backend is performing the tasks that are going to be presented. 

# RULES
  1. The backend's tasks will be in series, meaning that I want a specific logical entity (python file, function, whatever) responsible for the tasks that I'm going to describe. That entity's ONLY purpose will be performing ONLY that task, meaning that I want complete separation of concerns for the pipeline's tasks. 
   
  2. If an already existing implementation of the pipeline needs refactoring to comply with rule 1, treat is as a task. Tell me what is done differently and how would you refactor it. You should ALWAYS check the current implementation of what is described.

  3. Once a backend task finished, the front end HAS to update, like the pipeline says, if the user is browsing a page the contents of which are referenced by the backend. Remember, user experience is key.

  4. You will implement the pipeline's steps ONE by ONE, meaning that you'll follow the coding-style, decision management, etc like I've instructed you to, you'll write complete tests for each feature, run those tests, debug, and fix. Once all tests pass and you're confident that we can move to the next pipeline task, you'll let me know, and you'll ask for approval.
   
  5. Once we proceed and the previous task is marked as finished, I want you to update your TODO-.md file for the task, with the FINAL implementation details,the corrections that we made to the initial task based on our conversation, etc. Rename that file as DONE-.md and place it inside agent-info/. Let me then commit the changes and then we can proceed to the next task.


## PIPELINE

This is the description of the desired pipeline

# PHASE 1

1. User uploads a rosbag or a directory of rosbags or an archive of rosbags through the UI
2. Backend takes each rosbag and applies 2 CHECKS:
   i. Naming convention check, to reject rosbags that are not in form rosbag2_YYYY_MM_DD_HH-MM-SS_missionType
   ii. Checks what is the correct turtle_interfaces git commit hash depending on the date the rosbag was taken. To handle errors, we must:
        1. git checkout main , so that no divergent branches occur
        2. git pull, to get all recent changes (this could be done only for the first rosbag every 24h. So after 24hours pass, if a user uploads a new rosbag, this should be done again)
        3. Get the latest commit hash before the rosbag's date with git log --before "date". This is done for every rosbag 
3. If naming checks pass and the hash was found, update the database, fill its specific fields and place the rosbag in the filesystem with the directory convention: rosbags/year/car/track_date/rosbag_name/rosbag_name/, meaning that you'll save the rosbag inside a PARENT directory with the same name. If checks do not pass, do not accept and do not save the rosbag. Do not save the same rosbag twice, just like the current implementation
4. Update Frontend UI, if checks failed show an errormodal with the reason why (rosbag already exists, naming convention not followed, etc), and if it passes, also show the user and let them know, just like currently implemented
5. Place the rosbags in a hierarchical visual structure, just like currently implemented, on the left panel and under their name add a STATE indicator, with 4 different states:
   i. Pending inside a grey rectangle
   ii. Processing..., with a bar and percentage indication
   iii. READY inside a green rectangle
   iv. FAILED inside a red rectangle

The STATE of each rosbag is processed and updated in PHASE 2

# PHASE 2

1. All rosbags begin in Pending state
2. The Backend should group all Pending rosbags based on their turtle_interfaces commit hash
3. Iterating each group of rosbags (meaning for each commit hash), the backend should:
    1. Change the state of the grouped rosbags to Processing...
    2. Ensure that we have sourced the sbg_driver interfaces and the correct turtle_interfaces package version in our ros2 workspace. It should do the latter by:
        i. Checking if there is a cached version of the install files previously built.
        ii. If there is, source them.
        iii. If there isn't, checkout turtle_interfaces at the commit hash, colcon build turtle_interfaces, add the built install files to the cache pool, and THEN, source them.
        iv. Once the turtle_interfaces builds at the correct hash, checkout back into the main branch, so that we avoid conflicts
    3. Once the correct ros2_ws files are sourced, for each rosbag the backend should run a list of operations to extract rosbag metadata / processed files like:
        i. mcap convert rosbagName.db3 rosbagName.mcap
        ii. analyzeRB bag_folder/ -p velocity_control -o velocity_analysis.mat 
        iii. analyzeRB bag_folder/ -p ... -o ...
        iv. Add room for extra functionality here. The logic needs to be extendable, maybe I want to run more analyzeRB commands, maybe something else. Should be easy to do so.
    4. All the files generated from step 3 should be moved inside the PARENT ros2 directory, next to the actual rosbag directory. database information should be updated for these files too.
    5. If all these operations executed well for the rosbag, change state of rosbag to READY, else FAILED
4. Frontend should be update the state of the rosbags. If failed state, and the user CLICKS the specific rosbag that failed, an errormodal should appear explaining to the user why the rosbag processing failed.

After all of these have been implemented, we can continue with PHASE 3.