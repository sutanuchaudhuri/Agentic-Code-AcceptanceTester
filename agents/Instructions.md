# Extracts java files
Try to build a graph which contains the tree of the code structure

Create a dictionary mapping  the file names to file contevts

Create a  graph which explains the relationshiip between file name in other words, create a dependency chain



Check whether the project is a spring project .
If yes, extract all the endpoints and create a new project removing all files except the classes containing the endpoints and the models for inpiut and out put

The new project which is a subs=et of old one must be compilable

Finally use AI to explain what does the endpoint do ussing all the files from previous steps.As the files may be large , chunking might be needed before invoking OPEnAI