# Airfoils

The airfoil library of the Aircraft Designer.

- Every `.dat` file in this folder (Selig or Lednicer format) appears in the
  **Airfoil file** list on the Wing and Tail pages.
- The sidebar's **Airfoil Designer** button opens pythonFoil with this folder as its
  working folder. An airfoil saved here with pythonFoil's **Save .dat…** is
  assigned to the wing automatically, or to the tail if pythonFoil was opened
  from the Tail page.
- Configurations store these files as `Airfoils/<name>.dat`. They keep working
  when the program folder is moved.

Each file must hold a single airfoil element: two surfaces, each single-valued
in x, with real thickness. Files that do not meet this are rejected with the
reason.
